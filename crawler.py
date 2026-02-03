import subprocess
import time
import tempfile
import os
from typing import Dict, Any, Optional
from urllib.parse import urlparse
import requests
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException
from config import REQUEST_TIMEOUT, DELAY_FOR_JS_RENDER, MAX_CONTENT_LENGTH, SELENIUM_HEADLESS, SELENIUM_BROWSER
from logger import setup_logger

logger = setup_logger(__name__)


class Crawler:
    def __init__(self):
        self.selenium_driver = None

    def fetch_without_js_curl(self, url: str, user_agent: str) -> Dict[str, Any]:
        """Получение контента без JS через curl"""
        try:
            cmd = [
                'curl', '-s', '-L',
                '-A', user_agent,
                '-m', str(REQUEST_TIMEOUT),
                '--max-filesize', str(MAX_CONTENT_LENGTH),
                url
            ]

            start_time = time.time()
            result = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8')
            response_time = time.time() - start_time

            return {
                'success': result.returncode == 0,
                'content': result.stdout if result.returncode == 0 else '',
                'error': result.stderr if result.returncode != 0 else None,
                'response_time': response_time,
                'content_size': len(result.stdout)
            }
        except Exception as e:
            logger.error(f"Ошибка curl для {url}: {e}")
            return {'success': False, 'error': str(e)}

    def fetch_without_js_requests(self, url: str, user_agent: str) -> Dict[str, Any]:
        """Альтернативный метод через requests"""
        try:
            headers = {'User-Agent': user_agent}
            start_time = time.time()
            response = requests.get(url, headers=headers, timeout=REQUEST_TIMEOUT)
            response_time = time.time() - start_time

            return {
                'success': True,
                'content': response.text,
                'response_code': response.status_code,
                'response_time': response_time,
                'content_size': len(response.content),
                'encoding': response.encoding
            }
        except Exception as e:
            logger.error(f"Ошибка requests для {url}: {e}")
            return {'success': False, 'error': str(e)}

    def _init_selenium(self):
        """Инициализация Selenium драйвера"""
        if not self.selenium_driver:
            try:
                if SELENIUM_BROWSER == "chrome":
                    options = webdriver.ChromeOptions()
                    if SELENIUM_HEADLESS:
                        options.add_argument('--headless')
                    options.add_argument('--no-sandbox')
                    options.add_argument('--disable-dev-shm-usage')
                    options.add_argument('--disable-gpu')
                    options.add_argument('--disable-blink-features=AutomationControlled')
                    options.add_experimental_option('excludeSwitches', ['enable-automation'])
                    options.add_experimental_option('useAutomationExtension', False)

                    self.selenium_driver = webdriver.Chrome(options=options)

                    # Маскируем WebDriver
                    self.selenium_driver.execute_script(
                        "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
                    )

                elif SELENIUM_BROWSER == "firefox":
                    options = webdriver.FirefoxOptions()
                    if SELENIUM_HEADLESS:
                        options.add_argument('--headless')
                    self.selenium_driver = webdriver.Firefox(options=options)

                logger.info("Selenium драйвер инициализирован")
            except Exception as e:
                logger.error(f"Ошибка инициализации Selenium: {e}")
                raise

    def fetch_with_js(self, url: str, user_agent: str) -> Dict[str, Any]:
        """Получение контента с JS через Selenium"""
        try:
            self._init_selenium()

            # Установка User-Agent
            if SELENIUM_BROWSER == "chrome":
                self.selenium_driver.execute_cdp_cmd('Network.setUserAgentOverride', {
                    "userAgent": user_agent
                })

            start_time = time.time()
            logger.debug(f"Загрузка страницы {url}")
            self.selenium_driver.get(url)

            # Ожидание загрузки
            time.sleep(DELAY_FOR_JS_RENDER)

            # Дополнительное ожидание для динамического контента
            try:
                WebDriverWait(self.selenium_driver, 10).until(
                    EC.presence_of_element_located((By.TAG_NAME, "body"))
                )
            except TimeoutException:
                logger.warning(f"Таймаут ожидания для {url}")

            response_time = time.time() - start_time
            content = self.selenium_driver.page_source

            logger.debug(f"Страница загружена за {response_time:.2f} сек, размер: {len(content)} байт")

            return {
                'success': True,
                'content': content,
                'response_time': response_time,
                'content_size': len(content)
            }
        except Exception as e:
            logger.error(f"Ошибка Selenium для {url}: {e}")
            return {'success': False, 'error': str(e)}

    def close_selenium(self):
        """Закрытие Selenium драйвера"""
        if self.selenium_driver:
            try:
                self.selenium_driver.quit()
                logger.info("Selenium драйвер закрыт")
            except Exception as e:
                logger.error(f"Ошибка при закрытии Selenium драйвера: {e}")
            finally:
                self.selenium_driver = None
