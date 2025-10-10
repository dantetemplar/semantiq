import asyncio
import tempfile
import uuid
from pathlib import Path

import streamlit as st
from firebase_admin import credentials, firestore, initialize_app
from streamlit_cookies_manager import EncryptedCookieManager

from src.ai.analyzer import analyze_document
from src.ai.client import async_client, openai_client
from src.ai.parse_markitdown import parse
from src.config import prompts, settings
from src.data.checks import CheckManager
from src.logging_ import logger
from src.ui.components import apply_custom_styles, render_issue
from src.ui.diff import highlight_differences

# Set page configuration
st.set_page_config(
    page_title="SemantiQ.AI - Анализ документов",
    page_icon="⚖️",
    layout="wide",
)

logger.info("Preparing cookies")

cookie_manager = EncryptedCookieManager(
    # This prefix will get added to all your cookie names.
    # This way you can run your app on Streamlit Cloud without cookie name clashes with other apps.
    prefix="dantetemplar/semantiq/",
    # You should really setup a long COOKIES_PASSWORD secret if you're running on Streamlit Cloud.
    password=st.secrets["cookie_manager"]["password"],
)

if not cookie_manager.ready():
    # Wait for the component to load and send us current cookies.
    st.stop()


logger.info("Starting SemantiQ.AI application")


current_user_id = cookie_manager.get("user_id")

if not current_user_id:
    new_uuid = str(uuid.uuid4())
    cookie_manager["user_id"] = new_uuid
    current_user_id = new_uuid

# Custom CSS
apply_custom_styles()

# Sidebar
with st.sidebar:
    st.sidebar.title("SemantiQ.AI - Анализ документов")
    st.sidebar.markdown(
        "Инструмент для выявления проблемных мест в документах.\n\n"
        "Для получения полной версии пишите [@shmulev](https://t.me/shmulev)"
    )


@st.cache_resource
def get_firestore_client() -> firestore.Client:
    if "firestore-key" in st.secrets:
        as_dict = dict(st.secrets["firestore-key"])
        cred = credentials.Certificate(as_dict)
    else:
        cred = credentials.Certificate("firestore-key.json")
    try:
        initialize_app(cred)
    except ValueError:
        logger.error("Ошибка при инициализации Firebase", stack_info=True, exc_info=True)
    return firestore.client()


firestore_client = get_firestore_client()


@st.cache_resource
def get_check_manager(user_id: str) -> CheckManager:
    return CheckManager(firestore_client, user_id)


check_manager = get_check_manager(current_user_id)


@st.cache_data(ttl=3600)
def _get_example_criteria_files() -> list[str]:
    """Get list of example criteria files."""
    examples_dir = Path(__file__).parent / "examples"
    if not examples_dir.exists():
        return []
    return [str(f) for f in examples_dir.glob("Пример: Критерии*.pdf")]


async def _load_single_criteria(criteria_file: Path, shared_manager: CheckManager) -> tuple[bool, str]:
    """Load single criteria file asynchronously."""
    try:
        with open(criteria_file, "rb") as f:
            file_content = f.read()
        
        openai_file = await async_client.files.create(
            file=(criteria_file.name, file_content), 
            purpose="user_data"
        )
        
        response = await async_client.responses.create(
            model=settings.ai.openai_model,
            input=[
                {"role": "system", "content": prompts["system"]},
                {
                    "role": "user",
                    "content": [
                        {"type": "input_text", "text": prompts["criteria_user"]},
                        {"type": "input_file", "file_id": openai_file.id},
                    ],
                },
            ],
            store=True,
        )
        # double check if already exists
        existing_criterias = shared_manager.get_all_criteria(include_shared=False)
        if any(c.filename == criteria_file.name for c in existing_criterias):
            return True, criteria_file.name
        
        criteria_name = criteria_file.name
        shared_manager.add_criteria(
            name=criteria_name,
            file_id=openai_file.id,
            filename=criteria_file.name,
            previous_response_id=response.id,
            response_text=response.output_text,
        )
        logger.info(f"Загружены примеры критериев в общую коллекцию: {criteria_name}")
        return True, criteria_name
    except Exception:
        logger.error(f"Ошибка при загрузке примера критериев {criteria_file.name}", exc_info=True)
        return False, criteria_file.name


async def _load_example_criteria_async():
    """Load example criteria from examples folder into shared user 0000 asynchronously."""
    criteria_files_str = _get_example_criteria_files()
    if not criteria_files_str:
        return
    
    shared_manager = get_check_manager("0000")
    existing_criteria = {c.filename for c in shared_manager.get_all_criteria(include_shared=False)}
    
    files_to_load = [
        Path(f) for f in criteria_files_str 
        if Path(f).name not in existing_criteria
    ]
    
    if not files_to_load:
        return
    
    tasks = [_load_single_criteria(criteria_file, shared_manager) for criteria_file in files_to_load]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    success_count = sum(1 for r in results if isinstance(r, tuple) and r[0])
    logger.info(f"Загружено {success_count}/{len(files_to_load)} примеров критериев")


def load_example_criteria():
    """Synchronous wrapper for async criteria loading."""
    asyncio.run(_load_example_criteria_async())


try:
    with st.spinner("Загрузка примеров..."):
        load_example_criteria()
except Exception:
    logger.error("Ошибка при загрузке примеров критериев", exc_info=True)


def landing_page():
    st.markdown(
        """
        <style>
        .hero-section {
            text-align: center;
            padding: 3rem 1rem 2rem 1rem;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            border-radius: 15px;
            margin-bottom: 2rem;
            color: white;
        }
        .hero-title {
            font-size: 4rem;
            font-weight: 700;
            margin-bottom: 0.5rem;
            text-shadow: 2px 2px 4px rgba(0,0,0,0.2);
        }
        .hero-subtitle {
            font-size: 1.5rem;
            font-weight: 300;
            opacity: 0.95;
            margin-bottom: 1rem;
        }
        .feature-card {
            background: white;
            border: 1px solid #e0e0e0;
            border-radius: 12px;
            padding: 1.5rem;
            margin: 1rem 0;
            box-shadow: 0 2px 8px rgba(0,0,0,0.08);
            transition: transform 0.2s, box-shadow 0.2s;
        }
        .feature-card:hover {
            transform: translateY(-4px);
            box-shadow: 0 4px 16px rgba(0,0,0,0.12);
        }
        .feature-icon {
            font-size: 2.5rem;
            margin-bottom: 0.5rem;
        }
        .feature-title {
            font-size: 1.2rem;
            font-weight: 600;
            margin-bottom: 0.5rem;
            color: #1f2937;
        }
        .feature-text {
            color: #6b7280;
            font-size: 0.95rem;
            line-height: 1.5;
        }
        .cta-section {
            text-align: center;
            margin: 2rem 0;
        }
        .step-number {
            display: inline-flex;
            align-items: center;
            justify-content: center;
            width: 36px;
            height: 36px;
            min-width: 36px;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            border-radius: 50%;
            font-weight: 700;
            margin-right: 0.75rem;
            vertical-align: middle;
        }
        .step-item {
            display: flex;
            align-items: center;
            margin-bottom: 1.5rem;
        }
        .step-content {
            flex: 1;
        }
        </style>
        
        <div class="hero-section">
            <div class="hero-title">⚖️ SemantiQ.AI</div>
            <div class="hero-subtitle">Интеллектуальный анализ юридических документов на основе ИИ</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown("### ✨ Возможности платформы")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.markdown(
            """
            <div class="feature-card">
                <div class="feature-icon">📋</div>
                <div class="feature-title">Анализ документов</div>
                <div class="feature-text">
                    Автоматическая проверка документов по критериям с использованием GPT-5
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        
    with col2:
        st.markdown(
            """
            <div class="feature-card">
                <div class="feature-icon">🔍</div>
                <div class="feature-title">Поиск проблем</div>
                <div class="feature-text">
                    Выявление несоответствий, ошибок и проблемных мест с точными цитатами
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        
    with col3:
        st.markdown(
            """
            <div class="feature-card">
                <div class="feature-icon">⚡</div>
                <div class="feature-title">Быстрая обработка</div>
                <div class="feature-text">
                    Анализ контрактов, НПА и других документов за считанные минуты
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.markdown(
            """
            <div class="feature-card">
                <div class="feature-icon">📊</div>
                <div class="feature-title">История проверок</div>
                <div class="feature-text">
                    Сохранение всех проверок с возможностью повторного просмотра результатов
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        
    with col2:
        st.markdown(
            """
            <div class="feature-card">
                <div class="feature-icon">🎯</div>
                <div class="feature-title">Гибкие критерии</div>
                <div class="feature-text">
                    Создавайте собственные наборы критериев для разных типов документов
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        
    with col3:
        st.markdown(
            """
            <div class="feature-card">
                <div class="feature-icon">📄</div>
                <div class="feature-title">Все форматы</div>
                <div class="feature-text">
                    Поддержка PDF, Word, Excel, PowerPoint и текстового ввода
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("---")
    
    st.markdown("### 🚀 Как начать работу?")
    st.markdown(
        """
        <div style="padding: 1rem 0;">
            <div class="step-item">
                <span class="step-number">1</span>
                <div class="step-content" style="font-size: 1.1rem;">
                    <strong>Загрузите критерии</strong> — используйте готовые примеры или создайте свои
                </div>
            </div>
            <div class="step-item">
                <span class="step-number">2</span>
                <div class="step-content" style="font-size: 1.1rem;">
                    <strong>Выберите документ</strong> — загрузите файл или вставьте текст
                </div>
            </div>
            <div class="step-item">
                <span class="step-number">3</span>
                <div class="step-content" style="font-size: 1.1rem;">
                    <strong>Получите результат</strong> — детальный отчет с проблемными местами
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown("---")
    
    _new_check_page = st.Page(new_check_page, url_path="new_check")
    _criteria_page = st.Page(criteria_page, url_path="criteria")
    
    col1, col2 = st.columns([1, 1])
    with col1:
        st.page_link(_new_check_page, label="Начать проверку", icon="🚀", width="stretch")
    with col2:
        st.page_link(_criteria_page, label="Настроить критерии", icon="⚙️", width="stretch")

    st.markdown(
        """
        <div style="text-align: center; margin-top: 3rem; padding: 2rem; background: #f9fafb; border-radius: 10px;">
            <p style="color: #6b7280; font-size: 0.95rem;">
                💡 Для получения полной версии и консультаций обращайтесь 
                <a href="https://t.me/shmulev" target="_blank" style="color: #667eea; text-decoration: none; font-weight: 600;">@shmulev</a>
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def criteria_page():
    st.header("Управление критериями")

    # Show all existing criteria
    all_criteria = check_manager.get_all_criteria()
    shared_manager = get_check_manager("0000")
    shared_criteria_ids = {c.id for c in shared_manager.get_all_criteria(include_shared=False)}

    if all_criteria:
        st.subheader("Доступные критерии")
        for criteria in all_criteria:
            is_shared = criteria.id in shared_criteria_ids
            icon = "🌐" if is_shared else "📋"
            label = f"{icon} {criteria.name}" + (" (Общие)" if is_shared else "")
            
            with st.expander(label, expanded=False):
                col1, col2 = st.columns([3, 1])
                with col1:
                    st.info(f"**Файл:** {criteria.filename}")
                    st.caption(f"Дата: {criteria.timestamp.strftime('%Y-%m-%d %H:%M')}")
                    if criteria.response_text:
                        st.markdown("**Ответ модели:**")
                        st.markdown(criteria.response_text)
                with col2:
                    if is_shared:
                        st.caption("Общие критерии нельзя удалить")
                    else:
                        if st.button("Удалить", key=f"delete_{criteria.id}", type="secondary"):
                            try:
                                openai_client.files.delete(criteria.file_id)
                            except Exception as e:
                                logger.warning(f"Не удалось удалить файл из OpenAI: {e}")
                            check_manager.delete_criteria(criteria.id)
                            st.rerun()
    else:
        st.info("Критериев еще нет. Загрузите файл с критериями ниже.")

    st.markdown("---")

    # Upload new criteria file
    st.subheader("Добавить новый набор критериев")

    uploaded_file = st.file_uploader("Выберите файл с критериями (pdf)", type=["pdf"])
    criteria_name = st.text_input(
        "Название критериев", value=uploaded_file.name if uploaded_file else None, placeholder="Например: Критерии 2025"
    )

    if uploaded_file is not None and criteria_name:
        if st.button("Загрузить и обработать", type="primary"):
            try:
                # Upload to OpenAI
                openai_file = openai_client.files.create(file=uploaded_file, purpose="user_data")

                with st.spinner("Обработка файла критериев..."):
                    try:
                        response = openai_client.responses.create(
                            model=settings.ai.openai_model,
                            input=[
                                {"role": "system", "content": prompts["system"]},
                                {
                                    "role": "user",
                                    "content": [
                                        {"type": "input_text", "text": prompts["criteria_user"]},
                                        {"type": "input_file", "file_id": openai_file.id},
                                    ],
                                },
                            ],
                            store=True,
                        )

                        # Add to database
                        check_manager.add_criteria(
                            name=criteria_name,
                            file_id=openai_file.id,
                            filename=uploaded_file.name,
                            previous_response_id=response.id,
                            response_text=response.output_text,
                        )

                        st.success("✅ Критерии успешно добавлены!")
                        st.info(f"Ответ модели: {response.output_text}")
                        st.rerun()

                    except Exception as e:
                        logger.error("Ошибка при обработке файла критериев", stack_info=True)
                        openai_client.files.delete(openai_file.id)
                        st.error(f"Ошибка при обработке файла: {str(e)}")

            except Exception as e:
                logger.error("Ошибка при загрузке файла критериев", stack_info=True)
                st.error(f"Ошибка при загрузке файла: {str(e)}")
    elif uploaded_file and not criteria_name:
        st.warning("⚠️ Укажите название для критериев")


def new_check_page():
    st.header("Новая проверка")

    # Criteria selection
    all_criteria = check_manager.get_all_criteria()

    _criteria_page = st.Page(criteria_page, url_path="criteria")

    if not all_criteria:
        st.warning("⚠️ Критерии проверки не заданы. Для качественного анализа необходимо загрузить файл критериев.")
        selected_criteria = None
    else:
        st.subheader("Выбор критериев")
        criteria_options = [f"{c.name}" for c in all_criteria]
        selected_option = st.selectbox("Выберите набор критериев для проверки", criteria_options, index=0)
        selected_criteria = next(c for c in all_criteria if c.name == selected_option)

    st.page_link(_criteria_page, label="Перейти к настройке критериев", icon="⚙️", use_container_width=True)
    st.markdown("---")

    document_text = None
    document_name = None
    document_id_openai = None
    additional_context = None

    # File upload section
    st.subheader("Выбор документа")
    
    # Get example documents
    examples_dir = Path(__file__).parent / "examples"
    example_docs = []
    if examples_dir.exists():
        example_docs = [
            f for f in examples_dir.glob("Пример:*.pdf") 
            if "Критерии" not in f.name
        ]
        # Sort: normative acts first
        example_docs.sort(key=lambda f: (int("нормативн" not in f.name.lower()), f.name))
    
    # Build options for selectbox
    options = ["Загрузить свой файл"]
    if example_docs:
        example_names = [f"📄 {f.name}" for f in example_docs]
        options.extend(example_names)
    
    selected_option = st.selectbox(
        "Выберите документ для проверки",
        options,
        index=0
    )
    
    # Process selection
    uploaded_file = None
    selected_example = None
    
    if selected_option == "Загрузить свой файл":
        uploaded_file = st.file_uploader(
            "Загрузите документ для анализа (PDF, Word, RTF, PowerPoint, Excel)",
            type=["pdf", "docx", "rtf", "pptx", "xlsx"],
        )
    else:
        clean_name = selected_option.replace("📄 ", "")
        selected_example = next(f for f in example_docs if clean_name in f.name)
        with open(selected_example, "rb") as f:
            st.download_button(
                label="📥 Скачать выбранный пример",
                data=f.read(),
                file_name=selected_example.name,
                mime="application/pdf",
                use_container_width=True
            )

    # Process file (uploaded or example)
    file_to_process = None
    file_type = None
    if selected_example:
        with open(selected_example, "rb") as f:
            file_to_process = f.read()
        document_name = selected_example.name
        file_type = "application/pdf"
    elif uploaded_file:
        file_to_process = uploaded_file.getvalue()
        document_name = uploaded_file.name
        file_type = uploaded_file.type
    
    if file_to_process and file_type:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf" if file_type == "application/pdf" else "") as temp_file:
            temp_path = temp_file.name
            try:
                with st.spinner("Обработка документа..."):
                    temp_file.write(file_to_process)
                    temp_file.flush()
                    logger.info("Обработка документа...")
                    
                    if file_type == "application/pdf":
                        with open(temp_path, "rb") as pdf_file:
                            openai_file = openai_client.files.create(file=pdf_file, purpose="user_data")
                            document_id_openai = openai_file.id
                    else:
                        document_id_openai = None

                    try:
                        document_text = parse(Path(temp_path))
                        st.success(f"Документ '{document_name}' успешно загружен и предобработан")
                    except Exception:
                        logger.error("Ошибка при обработке документа", stack_info=True, exc_info=True)
                        st.error("Ошибка при обработке документа")
            finally:
                Path(temp_path).unlink(missing_ok=True)

    # Text input section
    manual_text = st.text_area(
        "Дополнительные пояснения (опционально)" if file_to_process else "Или введите текст для анализа",
        height=200 if file_to_process else 300,
        placeholder="Добавьте контекст или пояснения к документу..."
        if file_to_process
        else "Вставьте сюда текст документа для анализа...",
        key="manual_text_input",
    )

    # Determine what to analyze
    if file_to_process and manual_text:
        additional_context = manual_text
    elif manual_text and not file_to_process:
        document_text = manual_text
        document_name = "Введенный текст"

    # Analyze button
    can_analyze = (file_to_process or manual_text) and (selected_criteria is not None)
    if st.button("Анализировать", type="primary", disabled=not can_analyze):
        if document_text or document_id_openai:
            with st.spinner("Анализ документа (это может занять некоторое время)...", show_time=True):
                try:
                    result = asyncio.run(
                        analyze_document(document_id_openai, document_text, selected_criteria, additional_context)
                    )
                    if result:
                        check = check_manager.add_check(
                            document_text or "",
                            result.issues,
                            result.review,
                            document_name or "Без названия",
                            criteria_id=selected_criteria.id if selected_criteria else None,
                            accept=result.accept,
                        )

                        # Redirect to the check page
                        st.switch_page(
                            st.Page(
                                lambda c=check: check_page(c.id),
                                title=check.name,
                                icon="📄",
                                url_path=f"check_{check.id}",
                            )
                        )
                except Exception as e:
                    logger.error("Ошибка при анализе документа", stack_info=True, exc_info=True)
                    st.error(f"Ошибка при анализе документа: {str(e)}")


def check_page(check_id: str):
    check = check_manager.get_check(check_id)
    if check:
        status_icon = "✅" if check.accept else "❌"
        status_text = "Принят" if check.accept else "Не принят"
        st.header(f"{status_icon} Результат проверки: {check.name}")
        
        if check.accept:
            st.success(f"**Статус:** {status_text}")
        else:
            st.error(f"**Статус:** {status_text}")

        # Show which criteria were used
        if check.criteria_id:
            criteria = check_manager.get_criteria(check.criteria_id)
            if criteria:
                st.info(f"📋 Использованы критерии: **{criteria.name}**")
            else:
                st.caption("ℹ️ Критерии удалены")
        else:
            st.caption("ℹ️ Проверка без критериев")

        # Document section
        st.subheader("Текст документа")
        with st.expander("Показать/скрыть текст документа", expanded=False):
            st.text_area(
                label="Текст документа", value=check.document_text, height=200, disabled=True, label_visibility="hidden"
            )

        # Review section
        if check.review:
            st.markdown(check.review)

        # Issues section
        st.header("Проблемные места")
        if check.issues:
            st.info(f"Обнаружено проблемных мест: {len(check.issues)}")
            for i, issue in enumerate(check.issues, 1):
                render_issue(issue, i, highlight_differences)
        else:
            st.success("Проблемных мест в документе не обнаружено!")


# Create navigation
def create_pages():
    _landing_page = st.Page(landing_page, url_path="home", default=True)
    _criteria_page = st.Page(criteria_page, url_path="criteria")
    _new_check_page = st.Page(new_check_page, url_path="new_check")

    pages = [_landing_page, _criteria_page, _new_check_page]
    with st.sidebar:
        st.page_link(_landing_page, label="Главная", icon="🏠")
        st.page_link(_new_check_page, label="Новая проверка", icon="➕")
        st.page_link(_criteria_page, label="Настройка критериев", icon="⚙️")

    # Add check history in a scrollable container
    checks = check_manager.get_checks()
    if checks:
        with st.sidebar:
            st.markdown("### История проверок")

            history_container = st.container()
            with history_container:
                for check in checks:
                    page = st.Page(lambda c=check: check_page(c.id), url_path=f"check_{check.id}")
                    icon = "✅" if check.accept else "❌"
                    st.page_link(
                        page,
                        label=f"{icon} {check.name}",
                        icon=None,
                        use_container_width=True,
                    )
                    pages.append(page)

    return pages


pg = st.navigation(create_pages(), expanded=True, position="hidden")
pg.run()

# Footer
st._bottom.markdown(
    ":gray[Анализ документов выполняется с использованием искусственного интеллекта. Результаты анализа могут содержать неточности и требуют проверки человеком.]"
)
