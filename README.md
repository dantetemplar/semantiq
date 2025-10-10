# Pedantic Lawyer - Анализатор документов ЯНАО

Инструмент для выявления проблемных мест в нормативных правовых актах Ямало-Ненецкого автономного округа. Приложение
анализирует документы и выявляет потенциальные проблемы, такие как двусмысленность формулировок, нечеткое описание
требований, отсутствие ссылок на нормативные акты и другие юридические недостатки.

## Установка и запуск

1. Установить [Python 3.12+](https://www.python.org/downloads/), Установить [uv](https://github.com/astral-sh/uv)
2. Установить зависимости:
   ```bash
   uv sync
   ```
3. Настройте конфигурацию:
   - Создайте файл `.streamlit/config.toml` с настройками приложения:
     ```toml
     [ai]
     openai_base_url = "https://openrouter.ai/api/v1"
     openai_model = "openai/gpt-5-mini"
     ```
   - Создайте файл `.streamlit/secrets.toml` с секретными данными:
     ```toml
     [ai]
     openai_api_key = "ваш-api-ключ"  # Замените на ваш API ключ OpenRouter

     [firestore-key] # Скачайте с https://console.firebase.google.com/project/streamlit-semantiq/settings/serviceaccounts/adminsdk и переведите в toml формат
     type = "service_account"
     ...

     [cookie_manager]
     password = "1234567890"
     
     ```
4. Запустите приложение с помощью streamlit:
    ```bash
    streamlit run streamlit_app.py
    ```

После запуска приложение будет доступно в браузере по адресу http://localhost:8501

## Использование

1. Загрузите документ для анализа (поддерживаются форматы DOCX, PDF, RTF, TXT) или выберите один из примеров
2. Нажмите кнопку "Анализировать документ"
3. Просмотрите результаты анализа с выявленными проблемами, объяснениями и рекомендациями по исправлению
