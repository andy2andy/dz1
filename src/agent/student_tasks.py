"""
student_tasks.py

В этом файле студенты реализуют интеграцию с облачной LLM,
запуск pytest и формирование отчёта.

Все функции вызываются из orchestrator.py.
"""

from pathlib import Path
from typing import Any, Dict, Tuple


# ============================================================
# 1️⃣ Генерация тестов через облачную LLM
# ============================================================

async def generate_tests_with_llm(
    user_goal: str,
    features: Dict[str, Any],
    rag_chunks: Any,
    merged_source: str,
) -> str:
    """
    TODO (Students):

    1. Обратиться к облачной LLM (OpenAI / Anthropic / Azure / etc.)
    2. Передать:
       - user_goal
       - features
       - rag_chunks
       - merged_source (финальный код валидатора)
    3. Попросить LLM сгенерировать pytest-тесты
    4. Вернуть СТРОКУ с Python-кодом тестов

    Требование:
    - вернуть ТОЛЬКО код тестов
    - без markdown-блоков
    - без ```python
    """

    raise NotImplementedError("Implement LLM-based test generation")


# ============================================================
# 2️⃣ Preflight: проверка, что тесты запускаются
# ============================================================

async def preflight_tests(project_root: Path) -> Dict[str, Any]:
    """
    TODO (Students):

    1. Запустить:
       pytest --collect-only
       или
       pytest -q tests/test_order_validator.py

    2. Проверить:
       - тесты вообще собираются
       - нет синтаксических ошибок
       - файл импортируется

    Вернуть:
    {
        "exit_code": int,
        "output": str
    }
    """

    raise NotImplementedError("Implement pytest preflight check")


# ============================================================
# 3️⃣ Запуск тестов
# ============================================================

async def run_tests(project_root: Path) -> Dict[str, Any]:
    """
    TODO (Students):

    1. Запустить pytest
    2. Захватить stdout / stderr
    3. Вернуть:

    {
        "exit_code": int,
        "output": str
    }

    exit_code:
        0 = PASS
        !=0 = FAIL
    """

    raise NotImplementedError("Implement pytest execution")


# ============================================================
# 4️⃣ Разбор результата pytest
# ============================================================

def summarize_pytest_result(exit_code: int, output: str) -> Tuple[str, str]:
    """
    TODO (Students):

    1. По exit_code определить статус:
       0 -> PASS
       else -> FAIL

    2. Извлечь ключевые ошибки / traceback / failed tests

    Вернуть:
        status: "PASS" | "FAIL"
        findings: str  (краткое описание проблем)
    """

    raise NotImplementedError("Implement pytest result parsing")


# ============================================================
# 5️⃣ Что именно тестировалось
# ============================================================

def build_what_was_tested(features: Dict[str, Any], rag_chunks: Any) -> str:
    """
    TODO (Students):

    На основе:
        - features (из MCP анализа)
        - rag_chunks (контекст)

    Сформировать текст:
        - какие сценарии покрыты
        - какие edge cases
        - какие бизнес-правила

    Вернуть строку (markdown/plain text).
    """

    raise NotImplementedError("Implement coverage description builder")


# ============================================================
# 6️⃣ Финальный отчёт
# ============================================================

def render_test_report(
    user_goal: str,
    status: str,
    findings: str,
    pytest_output: str,
    what_was_tested: str,
    template_path: Path,
) -> str:
    """
    TODO (Students):

    1. Прочитать шаблон отчёта (template_path)
    2. Подставить:
       - user_goal
       - status
       - findings
       - pytest_output
       - what_was_tested

    3. Вернуть финальный markdown-отчёт
    """

    raise NotImplementedError("Implement report rendering")