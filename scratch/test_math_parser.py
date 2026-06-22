import re

def replace_fractions(text):
    while True:
        idx = text.find(r'\frac')
        if idx == -1:
            break
            
        num_start = text.find('{', idx + 5)
        if num_start == -1:
            break
            
        brace_count = 1
        num_end = -1
        for i in range(num_start + 1, len(text)):
            if text[i] == '{':
                brace_count += 1
            elif text[i] == '}':
                brace_count -= 1
                if brace_count == 0:
                    num_end = i
                    break
        if num_end == -1:
            break
            
        numerator = text[num_start + 1:num_end]
        
        den_start = text.find('{', num_end + 1)
        if den_start == -1:
            break
            
        brace_count = 1
        den_end = -1
        for i in range(den_start + 1, len(text)):
            if text[i] == '{':
                brace_count += 1
            elif text[i] == '}':
                brace_count -= 1
                if brace_count == 0:
                    den_end = i
                    break
        if den_end == -1:
            break
            
        denominator = text[den_start + 1:den_end]
        
        def is_simple(s):
            s = s.strip()
            for op in ['+', '-', '*', '/', '·', '×', '←', '→']:
                if op in s:
                    return False
            return True
            
        num_str = numerator if is_simple(numerator) else f"({numerator})"
        den_str = denominator if is_simple(denominator) else f"({denominator})"
        
        full_match_str = text[idx:den_end + 1]
        text = text.replace(full_match_str, f"{num_str} / {den_str}", 1)
        
    return text

def clean_latex(text):
    text = text.strip()
    if text.startswith('$$') and text.endswith('$$'):
        text = text[2:-2].strip()
    elif text.startswith('$') and text.endswith('$'):
        text = text[1:-1].strip()
        
    # Replace \left( and \right) with ( and )
    text = re.sub(r'\\left\s*\(', '(', text)
    text = re.sub(r'\\right\s*\)', ')', text)
    text = re.sub(r'\\left\s*\[', '[', text)
    text = re.sub(r'\\right\s*\]', ']', text)
    
    # Replace \_ with _
    text = text.replace(r'\_', '_')
    
    # Replace \text{something} with something
    while True:
        new_text = re.sub(r'\\text\s*\{([^{}]+)\}', r'\1', text)
        if new_text == text:
            break
        text = new_text

    # Replace \hat{\mathbb{E}} with Ê and \mathbb{E} with 𝔼
    # Replace \hat{A} with Â
    text = text.replace(r'\hat{\mathbb{E}}', 'Ê')
    text = text.replace(r'\mathbb{E}', '𝔼')
    text = text.replace(r'\hat{A}', 'Â')
    
    # Replace \pmod{x} -> mod x
    text = re.sub(r'\\pmod\s*\{([^{}]+)\}', r' mod \1', text)
    
    # Replace fractions recursively using custom parser
    text = replace_fractions(text)
        
    # Replace common LaTeX operators
    operators_no_boundary = [
        (r'\\mu', 'μ'),
        (r'\\alpha', 'α'),
        (r'\\beta', 'β'),
        (r'\\gamma', 'γ'),
        (r'\\delta', 'δ'),
        (r'\\Delta', 'Δ'),
        (r'\\epsilon', 'ε'),
        (r'\\theta', 'θ'),
        (r'\\lambda', 'λ'),
        (r'\\pi', 'π'),
        (r'\\sigma', 'σ'),
        (r'\\tau', 'τ'),
        (r'\\phi', 'φ'),
        (r'\\omega', 'ω'),
    ]
    
    operators_with_boundary = [
        (r'\\leftarrow\b', ' ← '),
        (r'\\rightarrow\b', ' → '),
        (r'\\le\b', ' ≤ '),
        (r'\\ge\b', ' ≥ '),
        (r'\\approx\b', ' ≈ '),
        (r'\\neq\b', ' ≠ '),
        (r'\\infty\b', ' ∞ '),
        (r'\\cdot\b', ' · '),
        (r'\\times\b', ' × '),
        (r'\\lceil\b', '⌈'),
        (r'\\rceil\b', '⌉'),
        (r'\\lfloor\b', '⌊'),
        (r'\\rfloor\b', '⌋'),
        (r'\\max(?![a-zA-Z])', 'max'),
        (r'\\min(?![a-zA-Z])', 'min'),
        (r'\\quad\b', '  '),
        (r'\\qquad\b', '    '),
        (r'\\clip\b', 'clip')
    ]
    
    for op, val in operators_no_boundary:
        text = re.sub(op, val, text)
        
    for op, val in operators_with_boundary:
        text = re.sub(op, val, text)
        
    return text

def format_math_text_simulate(text):
    cleaned = clean_latex(text)
    tokens = re.split(r'(\\\w+|[^\W_]+_[^\W_]+|[^\W_]+_{[^{}]+}|[^\W_]+\^[^\W_]+|[^\W_]+\^{?[^{}]+}?|[^\w\\]+|\\)', cleaned)
    
    result_runs = []
    for token in tokens:
        if not token:
            continue
        sub_braces = re.match(r'^([^\W_]+)_{([^{}]+)}$', token)
        if sub_braces:
            base, sub = sub_braces.groups()
            result_runs.append(f"[ITALIC:{base}][SUB:{sub}]")
            continue
        sub_single = re.match(r'^([^\W_]+)_([^\W_]+)$', token)
        if sub_single:
            base, sub = sub_single.groups()
            result_runs.append(f"[ITALIC:{base}][SUB:{sub}]")
            continue
        super_braces = re.match(r'^([^\W_]+)\^{([^{}]+)}$', token)
        if super_braces:
            base, sup = super_braces.groups()
            result_runs.append(f"[ITALIC:{base}][SUP:{sup}]")
            continue
        super_single = re.match(r'^([^\W_]+)\^([^\W_]+)$', token)
        if super_single:
            base, sup = super_single.groups()
            result_runs.append(f"[ITALIC:{base}][SUP:{sup}]")
            continue
        if token.startswith('\\'):
            cmd = token[1:]
            result_runs.append(f"[LATEX:{cmd}]")
            continue
        is_var = len(token.strip()) == 1 and token.strip().isalpha() and token.strip() not in ('v', 's', 'm', 'd', 'b')
        if is_var:
            result_runs.append(f"[VAR:{token}]")
        else:
            result_runs.append(f"[TEXT:{token}]")
            
    return "".join(result_runs)

# Test cases
formulas = [
    r"D_{\text{RA}} = T_{\text{MIB\_I}} + \frac{T_{\text{RAPeriod}}}{2} + T_{\text{sync}} + T_{\text{MIB\_RX}} + 2 \cdot T_{\text{PRE}}",
    r"E_{\text{RA}} = P_{\text{idle}} \cdot \left( T_{\text{MIB\_I}} + \frac{T_{\text{RAPeriod}}}{2} \right) + P_{\text{RX}} \cdot (T_{\text{sync}} + T_{\text{MIB\_RX}}) + P_{\text{TX}} \cdot 2 \cdot T_{\text{PRE}}",
]

print("Simulating custom fraction parsing:")
for formula in formulas:
    print(f"\nOriginal: {formula}")
    print(f"Cleaned:  {clean_latex(formula)}")
    print(f"Parsed:   {format_math_text_simulate(formula)}")
