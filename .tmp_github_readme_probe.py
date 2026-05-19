import requests, json
url='https://api.github.com/repos/MemPalace/mempalace/readme'
accepts=['application/vnd.github+json','application/vnd.github.raw']
results=[]
for acc in accepts:
    r=requests.get(url,headers={'User-Agent':'wechat-publisher-check-script','Accept':acc},timeout=30)
    preview=(r.text or '')[:100].replace('\n','\\n')
    flags={'has_content':False,'has_encoding':False,'has_body':False}
    try:
        j=r.json()
        if isinstance(j,dict):
            flags['has_content']='content' in j
            flags['has_encoding']='encoding' in j
            flags['has_body']='body' in j
    except Exception:
        pass
    results.append({'accept':acc,'status_code':r.status_code,'x_ratelimit_remaining':r.headers.get('x-ratelimit-remaining'),'json_key_flags':flags,'preview_first_100_chars':preview})
print('RESULTS_JSON_START')
print(json.dumps(results,ensure_ascii=False,indent=2))
print('RESULTS_JSON_END')
print('STRUCTURED_CONCLUSION_START')
for x in results:
    print(f"accept={x['accept']} | status={x['status_code']} | x-ratelimit-remaining={x['x_ratelimit_remaining']} | keys(content/encoding/body)={x['json_key_flags']['has_content']}/{x['json_key_flags']['has_encoding']}/{x['json_key_flags']['has_body']} | preview={x['preview_first_100_chars']}")
print('STRUCTURED_CONCLUSION_END')
