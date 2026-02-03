from peewee import *
from datetime import datetime
import logging
from config import DATABASE_FILE, TARGET_DOMAIN, DATETIME_STR

# Логгер для модуля моделей
logger = logging.getLogger(__name__)

# Инициализация базы данных с динамическим путем
db = SqliteDatabase(DATABASE_FILE, pragmas={
    'journal_mode': 'wal',
    'cache_size': -1024 * 64,
    'foreign_keys': 1,
    'ignore_check_constraints': 0,
    'synchronous': 0
})

logger.info(f"Используется база данных: {DATABASE_FILE}")


class BaseModel(Model):
    """Базовая модель для всех таблиц"""

    class Meta:
        database = db


class URL(BaseModel):
    """Таблица URL для проверки"""
    url_id = AutoField(primary_key=True)
    url = CharField(unique=True, max_length=2000)
    created_at = DateTimeField(default=datetime.now)

    class Meta:
        table_name = 'urls'


class UserAgent(BaseModel):
    """Таблица User Agents"""
    user_agent_id = AutoField(primary_key=True)
    name = CharField(unique=True, max_length=100)
    user_agent_string = TextField()

    class Meta:
        table_name = 'user_agents'


class Check(BaseModel):
    """Основная таблица проверок"""
    check_id = AutoField(primary_key=True)
    url = ForeignKeyField(URL, backref='checks', on_delete='CASCADE')
    user_agent = ForeignKeyField(UserAgent, backref='checks', on_delete='CASCADE')
    check_type = CharField(max_length=20)  # 'with_js' или 'without_js'
    check_date = DateTimeField(default=datetime.now)
    response_code = IntegerField(null=True)
    response_time = FloatField(null=True)
    content_size = IntegerField(null=True)

    class Meta:
        table_name = 'checks'
        indexes = (
            (('url', 'user_agent', 'check_type'), False),
        )


class CheckContent(BaseModel):
    """Результаты проверки контента"""
    content_id = AutoField(primary_key=True)
    check = ForeignKeyField(Check, backref='content_results', on_delete='CASCADE')
    title_exists = BooleanField(default=False)
    title_text = TextField(null=True)
    meta_description_exists = BooleanField(default=False)
    meta_description_text = TextField(null=True)
    h1_exists = BooleanField(default=False)
    h1_text = TextField(null=True)
    main_content_exists = BooleanField(default=False)
    main_content_preview = TextField(null=True)
    text_word_count = IntegerField(default=0)

    class Meta:
        table_name = 'check_content'


class CheckStructure(BaseModel):
    """Результаты проверки структуры"""
    structure_id = AutoField(primary_key=True)
    check = ForeignKeyField(Check, backref='structure_results', on_delete='CASCADE')
    h1_count = IntegerField(default=0)
    h2_count = IntegerField(default=0)
    h3_count = IntegerField(default=0)
    header_structure_valid = BooleanField(default=False)
    schema_org_exists = BooleanField(default=False)
    schema_types = TextField(null=True)
    structured_data_exists = BooleanField(default=False)
    canonical_url_exists = BooleanField(default=False)
    canonical_url = TextField(null=True)

    class Meta:
        table_name = 'check_structure'


class CheckImages(BaseModel):
    """Результаты проверки изображений"""
    images_id = AutoField(primary_key=True)
    check = ForeignKeyField(Check, backref='images_results', on_delete='CASCADE')
    image_count = IntegerField(default=0)
    image_with_alt_count = IntegerField(default=0)
    image_without_alt_count = IntegerField(default=0)
    image_with_src_count = IntegerField(default=0)

    class Meta:
        table_name = 'check_images'


class CheckMeta(BaseModel):
    """Результаты проверки мета-тегов"""
    meta_id = AutoField(primary_key=True)
    check = ForeignKeyField(Check, backref='meta_results', on_delete='CASCADE')
    viewport_exists = BooleanField(default=False)
    charset_exists = BooleanField(default=False)
    language_specified = BooleanField(default=False)
    language_value = CharField(max_length=10, null=True)
    responsive_design = BooleanField(default=False)
    robots_meta_exists = BooleanField(default=False)
    robots_meta_content = TextField(null=True)

    class Meta:
        table_name = 'check_meta'


class CheckComparison(BaseModel):
    """Сравнение результатов проверки с JS и без JS"""
    comparison_id = AutoField(primary_key=True)
    url = ForeignKeyField(URL, backref='comparisons', on_delete='CASCADE')
    user_agent = ForeignKeyField(UserAgent, backref='comparisons', on_delete='CASCADE')
    comparison_date = DateTimeField(default=datetime.now)
    content_match_percentage = FloatField(default=0.0)
    title_match = BooleanField(default=False)
    structure_match = BooleanField(default=False)
    issues_found = TextField(null=True)
    text_word_count_diff = IntegerField(default=0)

    class Meta:
        table_name = 'check_comparison'
        indexes = (
            (('url', 'user_agent'), False),
        )


def create_tables():
    """Создает таблицы в базе данных, если они не существуют"""
    try:
        with db:
            models = [
                URL, UserAgent, Check, CheckContent,
                CheckStructure, CheckImages, CheckMeta, CheckComparison
            ]
            db.create_tables(models, safe=True)
            logger.info("Таблицы базы данных проверены/созданы")
    except Exception as e:
        logger.error(f"Ошибка при создании таблиц DB: {e}")
        raise


def init_database():
    """Инициализация базы данных"""
    logger.info(f"Инициализация DB: {DATABASE_FILE}")

    # Проверка существования файла DB
    db_exists = DATABASE_FILE.exists()

    if db_exists:
        logger.info("Подключение к существующей DB")
    else:
        logger.info("Создание новой DB")

    # Создание таблиц
    create_tables()

    # Инициализация пользовательских агентов
    init_user_agents()


def init_user_agents():
    """Инициализация User Agents в базе данных"""
    from config import USER_AGENTS

    try:
        for name, ua_string in USER_AGENTS.items():
            UserAgent.get_or_create(
                name=name,
                defaults={'user_agent_string': ua_string}
            )
        logger.info(f"Инициализировано {len(USER_AGENTS)} User Agents")
    except Exception as e:
        logger.error(f"Ошибка при инициализации User Agents: {e}")


# При импорте модуля автоматически инициализируем базу данных
if __name__ != "__main__":
    init_database()
