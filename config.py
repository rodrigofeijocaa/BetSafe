import os
import streamlit as st
from dotenv import load_dotenv

load_dotenv()


def get_secret(name: str, default: str = "") -> str:
    val = os.getenv(name)
    if val and str(val).strip():
        return str(val).strip()
    try:
        if name in st.secrets and str(st.secrets[name]).strip():
            return str(st.secrets[name]).strip()
    except Exception:
        pass
    return default


def get_all_keys() -> dict[str, str]:
    return {
        "THE_ODDS_API_KEY": get_secret("THE_ODDS_API_KEY"),
        "APIFOOTBALL_KEY": get_secret("APIFOOTBALL_KEY"),
        "FOOTBALL_DATA_KEY": get_secret("FOOTBALL_DATA_KEY"),
        "GEMINI_API_KEY": get_secret("GEMINI_API_KEY"),
    }