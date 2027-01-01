"""Rule mapping frozen before the main run. shared() returns distinct (check, element) definite failures for the five shared checks."""
import re
def _axe(r, tag): return {"image-alt": "alt", "input-image-alt": "alt", "label": "label", "select-name": "label", "button-name": "button", "input-button-name": "button", "link-name": "link", "color-contrast": "contrast"}.get(r)
def _ibm(r, tag):
    if r == "input_label_exists": return "button" if tag == "BUTTON" else "label"
    return {"img_alt_valid": "alt", "a_text_purpose": "link", "text_contrast_sufficient": "contrast"}.get(r)
def _hcs(r, tag):
    if "1_4_3.G18.Fail" in r or "1_4_3.G145.Fail" in r: return "contrast"
    if "1_1_1.H30.2" in r or ".H91.A.NoContent" in r: return "link"
    if "1_1_1.H37" in r or "1_1_1.H36" in r: return "alt"
    if re.search(r"\.H91\.(Button|InputButton|InputSubmit|InputReset)\.Name", r): return "button"
    if "1_3_1.F68" in r or re.search(r"\.H91\.(Input\w*|Select|Textarea)\.Name", r): return "label"
MAP = {"axe": _axe, "ibm": _ibm, "hcs": _hcs}
def shared(engine, rows): return {(c, u) for rule, o, u, tag in rows if o == "F" and (c := MAP[engine](rule, tag))}
def native(rows): return {(rule, u) for rule, o, u, tag in rows if o == "F"}
