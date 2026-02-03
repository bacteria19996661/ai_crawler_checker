import sys
import time
import json
from pathlib import Path
from typing import List, Dict, Any
from datetime import datetime

# Путь к корневой директории
sys.path.append(str(Path(__file__).parent))

from config import URLS_FILE, RESULTS_DIR, TARGET_DOMAIN, DATETIME_STR, DATABASE_FILE, LOG_FILE
from models import db, URL, UserAgent, Check, CheckContent, CheckStructure, CheckImages, CheckMeta, CheckComparison
from crawler import Crawler
from checker import ContentChecker
from logger import setup_logger

logger = setup_logger(__name__)


class AICrawlerChecker:
    def __init__(self):
        self.crawler = Crawler()
        self.checker = ContentChecker()
        self.results_dir = RESULTS_DIR
        self.database_file = DATABASE_FILE
        self.log_file = LOG_FILE

        # Создаем подпапки для дополнительных результатов
        self.summary_dir = self.results_dir / "summary"
        self.summary_dir.mkdir(exist_ok=True)

    def load_urls(self) -> List[str]:
        """Загрузка URL из файла"""
        urls = []
        try:
            if URLS_FILE.exists():
                with open(URLS_FILE, 'r', encoding='utf-8') as f:
                    urls = [line.strip() for line in f if line.strip() and not line.startswith('#')]
                logger.info(f"Загружено {len(urls)} URL из файла")

                # Сохраняем список URL в папке результатов
                urls_file = self.results_dir / "checked_urls.txt"
                with open(urls_file, 'w', encoding='utf-8') as f:
                    f.write("\n".join(urls))
                logger.info(f"Список URL сохранен в {urls_file}")
            else:
                logger.warning(f"Файл {URLS_FILE} не найден. Создайте его и добавьте URL для проверки.")
        except Exception as e:
            logger.error(f"Ошибка при загрузке URL: {e}")

        return urls

    def save_check_results(self, check: Check, results: Dict[str, Any], category: str):
        """Сохранение результатов проверки в соответствующую таблицу"""
        try:
            if category == 'content':
                model_class = CheckContent
                allowed_fields = [
                    'title_exists', 'title_text', 'meta_description_exists',
                    'meta_description_text', 'h1_exists', 'h1_text',
                    'main_content_exists', 'main_content_preview', 'text_word_count'
                ]
            elif category == 'structure':
                model_class = CheckStructure
                allowed_fields = [
                    'h1_count', 'h2_count', 'h3_count', 'header_structure_valid',
                    'schema_org_exists', 'schema_types', 'structured_data_exists',
                    'canonical_url_exists', 'canonical_url'
                ]
            elif category == 'images':
                model_class = CheckImages
                allowed_fields = [
                    'image_count', 'image_with_alt_count',
                    'image_without_alt_count', 'image_with_src_count'
                ]
            elif category == 'meta':
                model_class = CheckMeta
                allowed_fields = [
                    'viewport_exists', 'charset_exists', 'language_specified',
                    'language_value', 'responsive_design', 'robots_meta_exists',
                    'robots_meta_content'
                ]
            else:
                logger.error(f"Неизвестная категория: {category}")
                return

            filtered_results = {
                key: value for key, value in results.items()
                if key in allowed_fields
            }
            filtered_results['check'] = check
            model_class.create(**filtered_results)

        except Exception as e:
            logger.error(f"Ошибка при сохранении результатов категории '{category}': {e}")

    def check_url(self, url: str, user_agent_name: str, user_agent_string: str):
        """Полная проверка одного URL с одним User Agent"""
        logger.info(f"Проверка {url} с User Agent: {user_agent_name}")

        try:
            url_obj, created = URL.get_or_create(url=url)
            if created:
                logger.debug(f"Добавлен новый URL: {url}")

            user_agent_obj = UserAgent.get(UserAgent.name == user_agent_name)

            results_without_js = {}
            results_with_js = {}

            # Проверка БЕЗ JavaScript
            logger.info(f"\nПроверка без JS...")
            result_without_js_data = self.crawler.fetch_without_js_curl(url, user_agent_string)

            if result_without_js_data['success']:
                check_without_js = Check.create(
                    url=url_obj,
                    user_agent=user_agent_obj,
                    check_type='without_js',
                    response_time=result_without_js_data['response_time'],
                    content_size=result_without_js_data['content_size']
                )

                soup_without_js = self.checker.parse_html(result_without_js_data['content'])

                content_results = self.checker.check_content(soup_without_js)
                structure_results = self.checker.check_structure(soup_without_js)
                image_results = self.checker.check_images(soup_without_js)
                meta_results = self.checker.check_meta(soup_without_js)

                self.save_check_results(check_without_js, content_results, 'content')
                self.save_check_results(check_without_js, structure_results, 'structure')
                self.save_check_results(check_without_js, image_results, 'images')
                self.save_check_results(check_without_js, meta_results, 'meta')

                results_without_js = {
                    **content_results,
                    **structure_results,
                    **image_results,
                    **meta_results
                }

                logger.info(
                    f"Без JS: {result_without_js_data['content_size']} байт, {content_results['text_word_count']} слов")
            else:
                logger.error(f"Ошибка при проверке без JS: {result_without_js_data.get('error')}")

            time.sleep(1)

            # Проверка С JavaScript
            logger.info(f"\nПроверка с JS...")
            result_with_js_data = self.crawler.fetch_with_js(url, user_agent_string)

            if result_with_js_data['success']:
                check_with_js = Check.create(
                    url=url_obj,
                    user_agent=user_agent_obj,
                    check_type='with_js',
                    response_time=result_with_js_data['response_time'],
                    content_size=result_with_js_data['content_size']
                )

                soup_with_js = self.checker.parse_html(result_with_js_data['content'])

                content_results_js = self.checker.check_content(soup_with_js)
                structure_results_js = self.checker.check_structure(soup_with_js)
                image_results_js = self.checker.check_images(soup_with_js)
                meta_results_js = self.checker.check_meta(soup_with_js)

                self.save_check_results(check_with_js, content_results_js, 'content')
                self.save_check_results(check_with_js, structure_results_js, 'structure')
                self.save_check_results(check_with_js, image_results_js, 'images')
                self.save_check_results(check_with_js, meta_results_js, 'meta')

                results_with_js = {
                    **content_results_js,
                    **structure_results_js,
                    **image_results_js,
                    **meta_results_js
                }

                logger.info(
                    f"С JS: {result_with_js_data['content_size']} байт, {content_results_js['text_word_count']} слов")

                # Сравниваем результаты
                if results_without_js and results_with_js:
                    comparison = self.checker.compare_results(results_with_js, results_without_js)

                    CheckComparison.create(
                        url=url_obj,
                        user_agent=user_agent_obj,
                        content_match_percentage=comparison['content_match_percentage'],
                        title_match=comparison['title_match'],
                        structure_match=comparison['structure_match'],
                        issues_found=comparison['issues_found'],
                        text_word_count_diff=comparison['text_word_count_diff']
                    )

                    logger.info(f"Сравнение:")
                    logger.info(f"Совпадение: {comparison['content_match_percentage']:.1f}%")
                    logger.info(f"Разница в словах: {comparison['text_word_count_diff']}")
                    if comparison['issues_found'] != 'Нет критических проблем':
                        logger.warning(f"Проблемы: {comparison['issues_found']}")
            else:
                logger.error(f"Ошибка при проверке с JS: {result_with_js_data.get('error')}")

            logger.info(f"Проверка завершена для {url}")

        except UserAgent.DoesNotExist:
            logger.error(f"User Agent '{user_agent_name}' не найден в базе данных")
        except Exception as e:
            logger.error(f"Ошибка при проверке URL {url}: {e}")
            import traceback
            logger.debug(traceback.format_exc())

    def save_summary_report(self):
        """Сохранение сводного отчета"""
        try:
            summary_file = self.summary_dir / f"summary_{TARGET_DOMAIN}_{DATETIME_STR}.json"

            summary = {
                "domain": TARGET_DOMAIN,
                "check_date": DATETIME_STR,
                "database_file": str(self.database_file),
                "log_file": str(self.log_file),
                "total_urls": URL.select().count(),
                "total_checks": Check.select().count(),
                "user_agents_count": UserAgent.select().count(),
                "with_js_checks": Check.select().where(Check.check_type == 'with_js').count(),
                "without_js_checks": Check.select().where(Check.check_type == 'without_js').count(),
                "comparisons_count": CheckComparison.select().count(),
            }

            # Статистика по сравнениям
            comparisons = CheckComparison.select()
            if comparisons:
                avg_match = sum(c.content_match_percentage for c in comparisons) / len(comparisons)
                summary["average_match_percentage"] = round(avg_match, 2)

                # Проблемные URL
                problematic = [c for c in comparisons if c.content_match_percentage < 80]
                summary["problematic_urls_count"] = len(problematic)
                summary["problematic_urls"] = [
                    {
                        "url": c.url.url,
                        "user_agent": c.user_agent.name,
                        "match_percentage": c.content_match_percentage,
                        "issues": c.issues_found
                    } for c in problematic[:10]  # Ограничиваем список
                ]

            with open(summary_file, 'w', encoding='utf-8') as f:
                json.dump(summary, f, indent=2, ensure_ascii=False)

            logger.info(f"Сводный отчет сохранен в {summary_file}")

        except Exception as e:
            logger.error(f"Ошибка при сохранении сводного отчета: {e}")

    def export_csv_results(self):
        """Экспорт результатов в CSV"""
        try:
            import csv

            # Экспорт сравнений
            csv_file = self.summary_dir / f"comparisons_{TARGET_DOMAIN}_{DATETIME_STR}.csv"

            with open(csv_file, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow([
                    'URL', 'User Agent', 'Match %', 'Title Match',
                    'Structure Match', 'Word Diff', 'Issues'
                ])

                for comp in CheckComparison.select():
                    writer.writerow([
                        comp.url.url,
                        comp.user_agent.name,
                        f"{comp.content_match_percentage:.1f}",
                        "TRUE" if comp.title_match else "FALSE",
                        "TRUE" if comp.structure_match else "FALSE",
                        comp.text_word_count_diff,
                        comp.issues_found
                    ])

            logger.info(f"Результаты экспортированы в CSV: {csv_file}")

        except Exception as e:
            logger.error(f"Ошибка при экспорте в CSV: {e}")

    def run(self):
        """Основной метод запуска проверки"""
        logger.info("\n" + "-" * 60)
        logger.info(f"Запуск проверки для домена: {TARGET_DOMAIN}")
        logger.info(f"Результаты будут сохранены в: {self.results_dir}")
        logger.info(f"База данных: {self.database_file}")
        logger.info(f"Лог файл: {self.log_file}")
        logger.info("\n")

        # Загрузка URL
        urls = self.load_urls()
        if not urls:
            logger.error("Нет URL для проверки")
            return

        # Статистика по доменам
        domains = {}
        for url in urls:
            try:
                from urllib.parse import urlparse
                parsed = urlparse(url)
                domain = parsed.netloc
                if domain:
                    domains[domain] = domains.get(domain, 0) + 1
            except:
                pass

        if len(domains) > 1:
            logger.warning(f"Обнаружены URL с разных доменов: {list(domains.keys())}")
            logger.warning(f"Результаты будут сохранены в папке для {TARGET_DOMAIN}")

        total_checks = len(urls) * UserAgent.select().count()
        logger.info(f"Всего запланировано проверок: {total_checks}")

        check_counter = 0

        with db.atomic():
            for url in urls:
                logger.info(f"\nПроверка URL: {url}")

                for user_agent in UserAgent.select():
                    check_counter += 1
                    logger.info(f"[{check_counter}/{total_checks}] User Agent: {user_agent.name}")

                    try:
                        self.check_url(
                            url,
                            user_agent.name,
                            user_agent.user_agent_string
                        )
                    except Exception as e:
                        logger.error(f"Ошибка при проверке: {e}")

                    time.sleep(2)

                time.sleep(3)

        # Закрытие ресурсов
        self.crawler.close_selenium()

        # Сохранение отчетов
        self.save_summary_report()
        self.export_csv_results()

        # Вывод итогов
        self.print_final_statistics()

    def print_final_statistics(self):
        """Вывод итоговой статистики"""
        try:
            total_urls = URL.select().count()
            total_checks = Check.select().count()

            logger.info("\n" + "ЗАВЕРШЕНО" + "\n")
            logger.info(f"Целевой домен: {TARGET_DOMAIN}")
            logger.info(f"Проверено URL: {total_urls}")
            logger.info(f"Выполнено проверок: {total_checks}")
            logger.info(f"Папка с результатами: {self.results_dir}")
            logger.info(f"База данных: {self.database_file.name}")
            logger.info(f"Логи: {self.log_file.name}")

            # Дополнительная статистика
            comparisons = CheckComparison.select()
            if comparisons:
                avg_match = sum(c.content_match_percentage for c in comparisons) / len(comparisons)
                problematic = len([c for c in comparisons if c.content_match_percentage < 80])

                logger.info(f"\nСТАТИСТИКА:")
                logger.info(f"Средний процент совпадения: {avg_match:.1f}%")
                logger.info(f"Проблемных URL (совпадение <80%): {problematic}")
                logger.info(
                    f"Точных совпадений: {len([c for c in comparisons if c.content_match_percentage == 100])}")

            logger.info("\nФайлы в папке результатов:")
            for item in self.results_dir.iterdir():
                if item.is_file():
                    size_kb = item.stat().st_size / 1024
                    logger.info(f"  {item.name} ({size_kb:.1f} KB)")

        except Exception as e:
            logger.error(f"Ошибка при выводе статистики: {e}")


def main():
    """Точка входа в программу"""
    try:
        checker = AICrawlerChecker()
        checker.run()
    except KeyboardInterrupt:
        logger.info("\nПроверка прервана пользователем")
    except Exception as e:
        logger.error(f"Критическая ошибка: {e}")
        import traceback
        logger.error(traceback.format_exc())
    finally:
        # Гарантия закрытия ресурсов
        if 'checker' in locals():
            checker.crawler.close_selenium()
            db.close()


if __name__ == "__main__":
    main()