import streamlit as st
from humanfriendly.text import dedent

from src.data.models import Issue


def apply_custom_styles():
    """Apply custom CSS styles to the Streamlit app."""
    st.markdown(
        """
    <style>
        /* Стили для блоков с проблемами */
        .issue-title {
            font-size: 1.25rem;
            font-weight: bold;
            margin-bottom: 1rem;
            color: #1F2937;
        }
        .citation-box {
            background-color: #FEF3C7;
            border-radius: 6px;
            padding: 15px;
            margin: 15px 0;
            font-family: 'Courier New', monospace;
            border-left: 4px solid #F59E0B;
            color: #92400E;
        }
        .recommendation-box {
            background-color: #D1FAE5;
            border-radius: 6px;
            padding: 15px;
            margin: 15px 0;
            border-left: 4px solid #10B981;
            color: #065F46;
        }
        .corrected-text-box {
            background-color: #F8FAFC;
            border-radius: 6px;
            padding: 15px;
            margin: 15px 0;
            font-family: 'Courier New', monospace;
            border-left: 4px solid #0EA5E9;
            color: #0C4A6E;
        }
    </style>
    """,
        unsafe_allow_html=True,
    )


def render_issue(issue: Issue, index: int, highlight_differences_func):
    """Render a single issue with all its components."""
    corrected_html = ""
    if issue.corrected_text and issue.citation != issue.corrected_text:
        highlighted_text = highlight_differences_func(issue.citation, issue.corrected_text)
        corrected_html = dedent(f"""
        <div class="corrected-text-box">
            <strong>Исправленный текст:</strong><br>{highlighted_text}
        </div>
        """)

    markdown_html = (
        dedent(f"""
        <span class="issue-box"/>
        <div class="issue-title">Проблема {index}: {issue.criterion}</div>
        <p><strong>Объяснение:</strong> {issue.explanation}</p>
        <div class="citation-box">
            <strong>Цитата:</strong><br>{issue.citation}
        </div>
        <div class="recommendation-box">
            <strong>Рекомендация:</strong><br>{issue.recommendation}
        </div>
        """)
        + corrected_html
    )

    st.markdown(markdown_html, unsafe_allow_html=True)
