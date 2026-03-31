# Практика MCP: объединение вариантов кода + тестирование на основе RAG + отчет

## Что вы получаете на входе
- 3 варианта исходного кода одного класса: `src/variants/order_validator_v*.py`
- 4 сервера инструментов MCP (STDIO):
  - `mcp_servers/code_analyzer_server.py` — считывает и объединяет код
  - `mcp_servers/rag_server.py` — индексирует документы + поиск
  - `mcp_servers/test_runner_server.py` — запускает pytest  # это вам нужно написать
  - `mcp_servers/report_server.py` — пишет отчет по шаблону   # это вам нужно написать
- Оркестратор (клиент MCP): `src/agent/orchestrator.py`
- Документы, используемые для «RAG»: `docs/testing_rules.md`, `docs/report_template.md`

## Настройка
```bash
python -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install -r requirements.txt
```

## Запуск
```bash
python -m src.agent.orchestrator
```

Артефакты:
- объединенный класс: `build/order_validator.py`
- сгенерированные тесты: `tests/test_order_validator.py`
- отчет: `build/test_report.md`

## Примечания
- Это *учебный* проект: «этап уточнения» является детерминированным.
  Замените его своим LLM+инструментом-планировщиком при обучении MCP.
- Стратегия слияния является эвристической (оценка ключевых слов), чтобы демонстрация была короткой.
  Вы можете развить ее до слияния на уровне AST + разрешения конфликтов.