#!/usr/bin/env python3
import json
from jinja2 import Environment, FileSystemLoader

# Test template rendering with tojson filter
env = Environment(loader=FileSystemLoader('templates'))

def safe_tojson(v, *args, **kwargs):
    try:
        return json.dumps(v, ensure_ascii=False, default=str)
    except Exception as e:
        print(f"[TOJSON ERROR] {e}")
        return json.dumps({"error": "Serialization failed"})

env.filters['tojson'] = safe_tojson

try:
    tpl = env.get_template('index.html')
    html = tpl.render(user='admin', history=[], last_app_url='')
    print('✓ Template renders successfully')
    print('✓ All checks passed')
except Exception as e:
    print(f'✗ Template rendering failed: {e}')
    import traceback
    traceback.print_exc()
