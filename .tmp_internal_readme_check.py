from scripts.github_ai_rankings import get_github_token, get_session, fetch_readme_text

t = get_github_token()
print('token_present=' + str(bool(t)))
print('token_length=' + str(len(t)))

session = get_session()
text = fetch_readme_text(session, 'MemPalace/mempalace')
print('readme_len=' + str(len(text)))
print('readme_preview=' + (text[:120].replace('\n',' ') if text else ''))
