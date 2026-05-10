import re
import os

filepath = 'main.py'
with open(filepath, 'r', encoding='utf-8') as f:
    content = f.read()

content = content.replace(
    'return templates.TemplateResponse("index.html", {"request": request})',
    'return templates.TemplateResponse(request=request, name="index.html", context={"request": request})'
)

def replacer(match):
    name = match.group(1)
    return f'request=request, name="{name}",\n' + match.group(0).split(',\n')[1].replace('{', 'context={')

content = re.sub(r'"([a-z]+\.html)",\n\s*\{', replacer, content)

with open(filepath, 'w', encoding='utf-8') as f:
    f.write(content)
