from scripts.github_ai_rankings import get_github_token, get_session, fetch_readme_text

token = get_github_token()
print(f"token_present={bool(token)}")
print(f"token_length={len(token) if token else 0}")

session = get_session(token)
text = fetch_readme_text(session, "MemPalace/mempalace")
text = text or ""
preview = text[:120].replace("\n", "\\n")
print(f"readme_len={len(text)}")
print(f"readme_preview_120={preview}")
