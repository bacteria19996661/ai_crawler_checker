from bs4 import BeautifulSoup
import re
import json
from typing import Dict, Any, Tuple, List

from logger import setup_logger

logger = setup_logger(__name__)


class ContentChecker:
    @staticmethod
    def parse_html(content: str) -> BeautifulSoup:
        """Парсинг HTML контента"""
        return BeautifulSoup(content, 'html.parser')

    @staticmethod
    def check_content(soup: BeautifulSoup) -> Dict[str, Any]:
        """Проверка основного контента"""
        results = {}

        # Проверка title
        title = soup.find('title')
        results['title_exists'] = title is not None
        results['title_text'] = title.string.strip() if title else None

        # Проверка meta description
        meta_desc = soup.find('meta', attrs={'name': 'description'})
        results['meta_description_exists'] = meta_desc is not None
        results['meta_description_text'] = meta_desc.get('content', '').strip() if meta_desc else None

        # Проверка H1
        h1 = soup.find('h1')
        results['h1_exists'] = h1 is not None
        results['h1_text'] = h1.get_text(strip=True) if h1 else None

        # Поиск основного контента
        main_content = (
                soup.find('main') or
                soup.find('article') or
                soup.find(id='content') or
                soup.find(class_=re.compile(r'content|main|article', re.I))
        )

        results['main_content_exists'] = main_content is not None

        if main_content:
            main_text = main_content.get_text(strip=True)
            results['main_content_preview'] = (
                main_text[:200] + '...' if len(main_text) > 200 else main_text
            )
            results['text_word_count'] = len(main_text.split())
        else:
            # Если нет явного main контента, считаем весь текст body
            body = soup.find('body')
            if body:
                body_text = body.get_text(strip=True)
                results['text_word_count'] = len(body_text.split())
            else:
                results['text_word_count'] = 0

        return results

    @staticmethod
    def check_structure(soup: BeautifulSoup) -> Dict[str, Any]:
        """Проверка структуры страницы"""
        results = {}

        # Заголовки
        results['h1_count'] = len(soup.find_all('h1'))
        results['h2_count'] = len(soup.find_all('h2'))
        results['h3_count'] = len(soup.find_all('h3'))

        # Проверка структуры заголовков (должен быть ровно один H1)
        results['header_structure_valid'] = results['h1_count'] == 1

        # Schema.org данные
        schema_tags = soup.find_all('script', type='application/ld+json')
        results['schema_org_exists'] = len(schema_tags) > 0

        schema_types = []
        for tag in schema_tags:
            try:
                if tag.string:
                    schema_data = json.loads(tag.string)
                    if isinstance(schema_data, dict) and '@type' in schema_data:
                        schema_type = schema_data['@type']
                        if isinstance(schema_type, list):
                            schema_types.extend(schema_type)
                        else:
                            schema_types.append(schema_type)
            except (json.JSONDecodeError, AttributeError) as e:
                logger.debug(f"Ошибка парсинга Schema.org: {e}")
                continue

        results['schema_types'] = ', '.join(set(schema_types)) if schema_types else None

        # Другие структурированные данные
        results['structured_data_exists'] = bool(
            schema_tags or
            soup.find_all(['article', 'section', 'nav', 'aside', 'header', 'footer'])
        )

        # Канонический URL
        canonical = soup.find('link', rel='canonical')
        results['canonical_url_exists'] = canonical is not None
        results['canonical_url'] = canonical.get('href') if canonical else None

        return results

    @staticmethod
    def check_images(soup: BeautifulSoup) -> Dict[str, Any]:
        """Проверка изображений"""
        images = soup.find_all('img')
        results = {
            'image_count': len(images),
            'image_with_alt_count': 0,
            'image_without_alt_count': 0,
            'image_with_src_count': 0
        }

        for img in images:
            alt = img.get('alt', '')
            if alt and alt.strip():
                results['image_with_alt_count'] += 1
            else:
                results['image_without_alt_count'] += 1

            if img.get('src'):
                results['image_with_src_count'] += 1

        return results

    @staticmethod
    def check_meta(soup: BeautifulSoup) -> Dict[str, Any]:
        """Проверка мета-тегов и других атрибутов"""
        results = {}

        # Viewport
        viewport = soup.find('meta', attrs={'name': 'viewport'})
        results['viewport_exists'] = viewport is not None

        # Charset
        charset = soup.find('meta', attrs={'charset': True})
        if not charset:
            charset = soup.find('meta', attrs={'http-equiv': 'Content-Type'})
        results['charset_exists'] = charset is not None

        # Язык
        html_tag = soup.find('html')
        results['language_specified'] = html_tag and 'lang' in html_tag.attrs
        results['language_value'] = html_tag.get('lang') if html_tag else None

        # Адаптивный дизайн
        style_tags = soup.find_all('style')
        link_css = soup.find_all('link', rel='stylesheet')
        css_content = ' '.join([str(tag) for tag in style_tags + link_css])
        results['responsive_design'] = (
                results['viewport_exists'] or
                '@media' in css_content or
                'responsive' in css_content.lower() or
                'viewport' in css_content.lower()
        )

        # Robots meta
        robots = soup.find('meta', attrs={'name': 'robots'})
        results['robots_meta_exists'] = robots is not None
        results['robots_meta_content'] = robots.get('content') if robots else None

        return results

    @staticmethod
    def compare_results(results_with_js: Dict[str, Any],
                        results_without_js: Dict[str, Any]) -> Dict[str, Any]:
        """Сравнение результатов проверки с JS и без JS"""
        comparison = {}

        # Сравнение заголовков
        title_with_js = results_with_js.get('title_text')
        title_without_js = results_without_js.get('title_text')
        comparison['title_match'] = title_with_js == title_without_js

        # Разница в количестве слов
        word_count_with_js = results_with_js.get('text_word_count', 0)
        word_count_without_js = results_without_js.get('text_word_count', 0)
        comparison['text_word_count_diff'] = abs(word_count_with_js - word_count_without_js)

        # Процент совпадения по ключевым параметрам
        key_fields = [
            'title_exists', 'meta_description_exists', 'h1_exists',
            'main_content_exists', 'schema_org_exists', 'canonical_url_exists'
        ]

        matching_fields = 0
        for field in key_fields:
            if (results_with_js.get(field) == results_without_js.get(field)):
                matching_fields += 1

        comparison['content_match_percentage'] = (
            (matching_fields / len(key_fields) * 100) if key_fields else 0
        )

        # Проверка структуры заголовков
        h1_match = (
                results_with_js.get('h1_count') == results_without_js.get('h1_count') and
                results_with_js.get('h2_count') == results_without_js.get('h2_count')
        )
        comparison['structure_match'] = h1_match

        # Выявление проблем
        issues = []

        # Большая разница в контенте
        if comparison['text_word_count_diff'] > 100:
            issues.append(
                f"Большая разница в количестве слов: {comparison['text_word_count_diff']}"
            )

        # Нет заголовка в одном из случаев
        if results_with_js.get('title_exists') != results_without_js.get('title_exists'):
            issues.append("Заголовок доступен только при одном способе проверки")

        # Нет основного контента
        if not results_with_js.get('main_content_exists') and not results_without_js.get('main_content_exists'):
            issues.append("Основной контент не найден в обоих случаях")
        elif results_with_js.get('main_content_exists') != results_without_js.get('main_content_exists'):
            issues.append("Основной контент доступен только при одном способе проверки")

        comparison['issues_found'] = '; '.join(issues) if issues else 'Нет критических проблем'

        return comparison
