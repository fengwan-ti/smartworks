# -*- coding: utf-8 -*-
"""用 Node 真正解析 JS / Vue 的 script 段，抓语法错误（不是括号计数）。

为什么需要：
  今晚踩过一次坑 —— PowerShell here-string 把反引号和 ${} 吃掉了，
  生成出 `request.patch( + '' + '/x//' + '' + , data)` 这种括号平衡但语法非法的代码。
  括号计数查不出来，只有真正的 parser 能查出来。

做法：
  ESM 不能直接喂 node --check，所以先做等价改写再检查：
    import X from 'y'                -> const X = null
    import { a, b as c } from 'y'    -> const { a, b: c } = {}
    import * as ns from 'y'          -> const ns = {}
    import 'y'                       -> (删除)
    export function f()              -> function f()
    export default X                 -> const __default = X
    export { a, b }                  -> (删除)
  然后写 .cjs 交 node --check。
"""
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8')

# 2026-12-14：原来两个路径写死在 A 的机器上（C:\Users\Lenovo\...），
# 换台机器跑会 os.walk 出 0 个文件、照样 0 错误退出（假绿）。
# 现在 ROOT 按脚本位置推、NODE 先查 PATH，找不到再报明确错误。
ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    'frontend', 'src')
NODE = shutil.which('node') or shutil.which('node.exe')
if not NODE:
    raise SystemExit('  [错误] 找不到 node，请先装 Node.js（18+）并加入 PATH')
if not os.path.isdir(ROOT):
    raise SystemExit('  [错误] 前端目录不存在：%s' % ROOT)


def _fix_alias(names):
    return re.sub(r'(\w+)\s+as\s+(\w+)', r'\1: \2', names)


def to_cjs(code):
    # 1) import 各种形态（先处理带花括号的，再处理默认导入）
    code = re.sub(
        r"import\s+(\w+)\s*,\s*\{([^}]*)\}\s*from\s*['\"][^'\"]+['\"]",
        lambda m: 'const %s = null; const {%s} = {}' % (m.group(1), _fix_alias(m.group(2))),
        code, flags=re.S)
    code = re.sub(
        r"import\s*\{([^}]*)\}\s*from\s*['\"][^'\"]+['\"]",
        lambda m: 'const {%s} = {}' % _fix_alias(m.group(1)),
        code, flags=re.S)
    code = re.sub(
        r"import\s*\*\s*as\s+(\w+)\s*from\s*['\"][^'\"]+['\"]",
        lambda m: 'const %s = {}' % m.group(1), code)
    code = re.sub(
        r"import\s+(\w+)\s*from\s*['\"][^'\"]+['\"]",
        lambda m: 'const %s = null' % m.group(1), code)
    code = re.sub(r"import\s+['\"][^'\"]+['\"]", '', code)

    # 2) export 各种形态
    code = re.sub(r"\bexport\s+async\s+function\b", 'async function', code)
    code = re.sub(r"\bexport\s+function\b", 'function', code)
    code = re.sub(r"\bexport\s+const\b", 'const', code)
    code = re.sub(r"\bexport\s+let\b", 'let', code)
    code = re.sub(r"\bexport\s+class\b", 'class', code)
    code = re.sub(r"\bexport\s+default\s+", 'const __default = ', code)
    code = re.sub(r"\bexport\s*\{[^}]*\}\s*(?:from\s*['\"][^'\"]+['\"])?", '', code, flags=re.S)
    code = re.sub(r"\bexport\s*\*\s*from\s*['\"][^'\"]+['\"]", '', code)
    # 保留对象表达式语义，避免行首 import.meta.hot 被解析成语句块。
    code = code.replace('import.meta.env', '({})').replace('import.meta', '({})')
    return code


def check_code(code):
    tmp = tempfile.NamedTemporaryFile('w', suffix='.cjs', delete=False, encoding='utf-8')
    tmp.write(to_cjs(code))
    tmp.close()
    try:
        r = subprocess.run([NODE, '--check', tmp.name], capture_output=True)
        if r.returncode == 0:
            return True, ''
        err = (r.stderr or b'').decode('utf-8', errors='replace')
        keep = [l.strip() for l in err.splitlines()
                if l.strip() and 'Warning:' not in l and not l.strip().startswith('(Use')]
        return False, ' | '.join(keep[:5])[:360]
    finally:
        os.unlink(tmp.name)


def extract_vue_script(path):
    code = io.open(path, encoding='utf-8').read()
    m = re.search(r'<script[^>]*>(.*?)</script>', code, re.S)
    return m.group(1) if m else None


def main():
    # targets 里存 (要检查的代码, 用于显示的文件路径)
    # 故意不落盘：第一版把 .vue 的 script 段写到 frontend/.jscheck，
    # 结果 58 个临时文件被 git add -A 误提交；改成放系统临时目录又被沙箱拦。
    # 所以这里直接把代码字符串交给 check_code（它内部用 NamedTemporaryFile）。
    targets = []
    for root, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in ('node_modules', 'dist')]
        for f in sorted(files):
            p = os.path.join(root, f)
            if f.endswith('.js'):
                targets.append((io.open(p, encoding='utf-8').read(), p))
            elif f.endswith('.vue'):
                js = extract_vue_script(p)
                if js:
                    targets.append((js, p))

    bad = 0
    for code, origin in targets:
        ok, err = check_code(code)
        label = os.path.relpath(origin, ROOT).replace('\\', '/')
        if not ok:
            bad += 1
            print('  [语法错误] %s' % label)
            print('      %s' % err)
    print()
    print('  检查 %d 个文件（含 .vue 的 script 段），语法错误 %d 个' % (len(targets), bad))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
