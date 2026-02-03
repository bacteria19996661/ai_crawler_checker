import logging
from pathlib import Path
import os
from urllib.parse import urlparse
from datetime import datetime
import sys

# Базовый путь
BASE_DIR = Path(__file__).parent


# Параметры для динамического формирования путей
def extract_domain(url: str) -> str:
    """Извлечение домена из URL"""
    try:
        parsed = urlparse(url)
        domain = parsed.netloc
        if domain.startswith('www.'):
            domain = domain[4:]
        # Заменяем точки на подчеркивания для имени файла
        safe_domain = domain.replace('.', '_')
        return safe_domain
    except:
        return "unknown_domain"


# Домен для создания папки
def get_target_domain():
    """Получение домена из файла urls.txt или аргументов"""
    # Проверка аргументов командной строки
    if len(sys.argv) > 1:
        domain_arg = sys.argv[1]
        return extract_domain(domain_arg)

    # Чтение из urls.txt
    URLS_FILE = BASE_DIR / "urls.txt"
    if URLS_FILE.exists():
        try:
            with open(URLS_FILE, 'r', encoding='utf-8') as f:
                lines = [line.strip() for line in f if line.strip() and not line.startswith('#')]
                if lines:
                    return extract_domain(lines[0])
        except:
            pass

    return "default_domain"


# Динамические пути
TARGET_DOMAIN = get_target_domain()
DATETIME_STR = datetime.now().strftime("%Y-%m-%d_%H-%M")

# Папка для результатов
RESULTS_DIR = BASE_DIR / "results" / TARGET_DOMAIN
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

# Файлы с датой и доменом
DATABASE_FILE = RESULTS_DIR / f"ai_crawlers_{TARGET_DOMAIN}_{DATETIME_STR}.db"
LOG_FILE = RESULTS_DIR / f"ai_crawlers_{TARGET_DOMAIN}_{DATETIME_STR}.log"
URLS_FILE = BASE_DIR / "urls.txt"

# User Agents для ИИ-краулеров (дополненный список)
USER_AGENTS = {
    # Основные AI-краулеры
    "gptbot": "GPTBot/1.0 (+https://openai.com/gptbot)",
    "claudebot": "ClaudeBot/1.0 (+https://www.anthropic.com/claudebot)",
    "google_extended": "Google-Extended",
    "googlebot": "Googlebot/2.1 (+http://www.google.com/bot.html)",
    "bingbot": "Mozilla/5.0 (compatible; bingbot/2.0; +http://www.bing.com/bingbot.htm)",
    "chatgpt_user": "ChatGPT-User",
    "ia_archiver": "ia_archiver/1.0",

    # AI-поисковики и исследовательские системы
    "perplexity_ai": "Mozilla/5.0 (compatible; PerplexityBot/1.0; +https://www.perplexity.ai)",
    "perplexity_ai_research": "Mozilla/5.0 (compatible; Perplexity-Research/1.0; +https://www.perplexity.ai) AppleWebKit/537.36",

    "microsoft_copilot": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0 (compatible; BingChat/1.0)",
    "microsoft_copilot_precise": "Mozilla/5.0 (compatible; Microsoft-Copilot-Precise/1.0; +https://www.bing.com/chat)",

    "you_com": "Mozilla/5.0 (compatible; YouBot/1.0; +https://www.you.com) AppleWebKit/537.36",
    "you_com_ai": "Mozilla/5.0 (compatible; YouAI/1.0; +https://you.com)",

    "phind_com": "Mozilla/5.0 (compatible; PhindBot/1.0; +https://www.phind.com) AppleWebKit/537.36",
    "phind_research": "Mozilla/5.0 (compatible; Phind-Research/1.0; technical queries)",

    "komodo_ai": "Mozilla/5.0 (compatible; KomodoBot/1.0; +https://serpapi.com) AppleWebKit/537.36",
    "komodo_research": "Mozilla/5.0 (compatible; Komodo-Research/1.0; sources verification)",

    "andi_search": "Mozilla/5.0 (compatible; AndiBot/1.0; +https://www.andisearch.com) AppleWebKit/537.36",
    "andi_factcheck": "Mozilla/5.0 (compatible; Andi-FactCheck/1.0; factual verification)",

    "metaphor_systems": "Mozilla/5.0 (compatible; MetaphorBot/1.0; +https://www.metaphor.systems)",
    "metaphor_semantic": "Mozilla/5.0 (compatible; Metaphor-Semantic/1.0; semantic search)",

    "exa_ai": "Mozilla/5.0 (compatible; ExaBot/1.0; +https://www.exa.ai)",
    "exa_semantic": "Mozilla/5.0 (compatible; Exa-Semantic/1.0; semantic understanding)",

    # Дополнительные AI-агенты
    "brave_search_ai": "Mozilla/5.0 (compatible; Brave-AI/1.0; +https://search.brave.com)",
    "kagi_ai": "Mozilla/5.0 (compatible; Kagi-AI/1.0; +https://kagi.com)",
    "neeva_ai": "Mozilla/5.0 (compatible; NeevaAI/1.0; +https://neeva.com)",
    "qwant_ai": "Mozilla/5.0 (compatible; Qwant-AI/1.0; +https://www.qwant.com)",

    # Академические и научные краулеры
    "semantic_scholar": "Mozilla/5.0 (compatible; SemanticScholarBot/1.0; +https://www.semanticscholar.org)",
    "arxiv_crawler": "arxiv.org/1.0 (for academic research)",
    "researchgate_bot": "ResearchGateBot/1.0 (research article indexing)",
}

# Параметры проверки
REQUEST_TIMEOUT = 30
DELAY_FOR_JS_RENDER = 3
MAX_CONTENT_LENGTH = 1000000

# Параметры Selenium
SELENIUM_HEADLESS = True
SELENIUM_BROWSER = "chrome"

# Настройки логирования
LOG_LEVEL = logging.INFO
LOG_FORMAT = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
LOG_DATE_FORMAT = '%Y-%m-%d %H:%M:%S'

# Дополнительные настройки
CHUNK_SIZE = 10  # количество URL для одновременной проверки
SAVE_INTERVAL = 5  # сохранение результатов каждые N URL
