from __future__ import annotations

import streamlit as st


CSS = """
<style>
/* Hide Streamlit chrome */
#MainMenu {visibility: hidden;}
footer {visibility: hidden;}
header {visibility: hidden;}

/* Page padding */
.block-container {
  padding-top: 1.2rem;
  padding-bottom: 2.5rem;
  max-width: 1250px;
}

/* Card */
.cn-card {
  border: 1px solid rgba(15, 23, 42, 0.08);
  background: white;
  border-radius: 14px;
  padding: 14px 16px;
  box-shadow: 0 6px 18px rgba(15, 23, 42, 0.06);
}
.cn-card .kicker {
  font-size: 0.78rem;
  color: rgba(15, 23, 42, 0.65);
  letter-spacing: 0.02em;
  margin-bottom: 0.25rem;
  text-transform: uppercase;
}
.cn-card .value {
  font-size: 1.65rem;
  font-weight: 700;
  color: #0f172a;
  line-height: 1.2;
}
.cn-card .delta {
  margin-top: 0.25rem;
  font-size: 0.9rem;
  color: rgba(15, 23, 42, 0.72);
}

/* Section title */
.cn-section-title {
  font-size: 1.05rem;
  font-weight: 700;
  color: #0f172a;
  margin: 0.1rem 0 0.6rem 0;
}

/* Subtle help text */
.cn-help {
  color: rgba(15, 23, 42, 0.68);
  font-size: 0.92rem;
}

/* Pills */
.cn-pill {
  display: inline-block;
  padding: 4px 10px;
  border-radius: 999px;
  border: 1px solid rgba(15, 23, 42, 0.12);
  background: rgba(15, 23, 42, 0.04);
  font-size: 0.82rem;
  color: rgba(15, 23, 42, 0.85);
  margin-right: 6px;
}

/* DataFrame tweaks */
[data-testid="stDataFrame"] {
  border: 1px solid rgba(15, 23, 42, 0.08);
  border-radius: 12px;
  overflow: hidden;
}
</style>
"""


def apply_global_style() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def pill(text: str) -> None:
    st.markdown(f'<span class="cn-pill">{text}</span>', unsafe_allow_html=True)


def card(kicker: str, value: str, delta: str | None = None) -> None:
    delta_html = f'<div class="delta">{delta}</div>' if delta else ""
    st.markdown(
        f"""
        <div class="cn-card">
          <div class="kicker">{kicker}</div>
          <div class="value">{value}</div>
          {delta_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def section_title(text: str) -> None:
    st.markdown(f'<div class="cn-section-title">{text}</div>', unsafe_allow_html=True)


def help_text(text: str) -> None:
    st.markdown(f'<div class="cn-help">{text}</div>', unsafe_allow_html=True)
