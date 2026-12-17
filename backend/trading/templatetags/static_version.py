"""정적 자산 URL에 파일 변경 시각(mtime)을 버전으로 붙여 브라우저 캐시를 무효화한다(T-013 P1).

CSS가 바뀌면(재빌드 시 mtime 변경) URL의 ?v= 값이 달라져 기존 브라우저가 새 파일을 받는다.
개발용 최소 구현이며 새 패키지·CDN을 추가하지 않는다. 파일을 못 찾으면 버전 없이 반환한다.
"""

import os

from django import template
from django.contrib.staticfiles import finders
from django.templatetags.static import static

register = template.Library()


@register.simple_tag
def static_v(path):
    url = static(path)
    abs_path = finders.find(path)
    if abs_path:
        try:
            return f"{url}?v={int(os.path.getmtime(abs_path))}"
        except OSError:
            pass
    return url
