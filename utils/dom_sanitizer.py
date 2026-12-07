from bs4 import BeautifulSoup, Comment
import re


class DOMSanitizer:
    """
    Distills raw HTML into a clean, token-efficient interactive DOM snapshot
    for the OpenAI Self-Healing Agent using Python's built-in html.parser.
    """
    ALLOWED_ATTRIBUTES = {
        'id', 'name', 'type', 'placeholder', 'aria-label', 
        'data-testid', 'role', 'value', 'href', 'title', 'class'
    }
    
    TAGS_TO_REMOVE = [
        'script', 'style', 'noscript', 'svg', 'path', 
        'meta', 'link', 'head', 'img', 'video', 'audio'
    ]

    @classmethod
    def extract_clean_dom(cls, raw_html: str, max_chars: int = 45000) -> str:
        # Uses built-in 'html.parser' - no C++ lxml compilation required
        soup = BeautifulSoup(raw_html, 'html.parser')

        # 1. Strip non-interactive/heavy tags
        for tag in soup(cls.TAGS_TO_REMOVE):
            tag.decompose()

        # 2. Strip HTML comments
        for comment in soup.find_all(string=lambda text: isinstance(text, Comment)):
            comment.extract()

        # 3. Filter attributes to keep only selector-relevant metadata
        for tag in soup.find_all(True):
            clean_attrs = {}
            for attr, val in list(tag.attrs.items()):
                if attr in cls.ALLOWED_ATTRIBUTES or attr.startswith('data-'):
                    if attr == 'class' and isinstance(val, list):
                        clean_attrs[attr] = " ".join(val[:4])
                    else:
                        clean_attrs[attr] = val
            tag.attrs = clean_attrs

        # 4. Collapse whitespace
        cleaned_html = str(soup.body if soup.body else soup)
        cleaned_html = re.sub(r'\s+', ' ', cleaned_html)
        
        return cleaned_html[:max_chars]