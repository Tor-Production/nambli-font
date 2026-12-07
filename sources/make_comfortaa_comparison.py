# Copyright 2026 The Nambli Project Authors
# SPDX-License-Identifier: OFL-1.1
"""Offline, exact-outline comparison; reference Comfortaa binaries are unmodified."""
import argparse
import hashlib
import json
import shutil
import unicodedata
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.boundsPen import BoundsPen


def dump(path, value, prefix=''):
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(value, ensure_ascii=False, separators=(',', ':'))
    path.write_text(prefix + text + (';' if prefix else ''), encoding='utf-8', newline='\n')


def read_font(path, family):
    font = TTFont(path)
    cmap = font.getBestCmap()
    glyphset = font.getGlyphSet()
    weight = font['OS/2'].usWeightClass
    italic = bool(font['head'].macStyle & 2)
    key = family[0].lower() + str(weight) + ('i' if italic else '')
    glyphs = {}
    for name in font.getGlyphOrder():
        pen = SVGPathPen(glyphset)
        glyphset[name].draw(pen)
        bounds = BoundsPen(glyphset)
        glyphset[name].draw(bounds)
        points, ends, flags = font['glyf'][name].getCoordinates(font['glyf'])
        glyphs[name] = {
            'd': pen.getCommands(), 'b': bounds.bounds,
            'w': font['hmtx'].metrics[name][0],
            'p': [[round(x, 4), round(y, 4), int(flag & 1)] for (x, y), flag in zip(points, flags)],
            'e': list(ends),
        }
    meta = {
        'id': key, 'family': family, 'filename': path.name,
        'version': font['name'].getDebugName(5),
        'style': font['name'].getDebugName(17) or font['name'].getDebugName(2),
        'weight': weight, 'italic': italic,
        'upm': font['head'].unitsPerEm,
        'xHeight': getattr(font['OS/2'], 'sxHeight', None),
        'capHeight': getattr(font['OS/2'], 'sCapHeight', None),
        'encodedCharacters': len(cmap), 'glyphCount': len(glyphs),
        'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
        'cmap': {str(cp): name for cp, name in cmap.items()},
        'unencoded': [name for name in glyphs if name not in set(cmap.values())],
    }
    return meta, glyphs


def script_for(cp):
    name = unicodedata.name(chr(cp), '')
    for script, label in [('LATIN', 'Латиниця'), ('CYRILLIC', 'Кирилиця'), ('GREEK', 'Грецька')]:
        if script in name:
            return label
    if unicodedata.category(chr(cp)).startswith('M'):
        return 'Діакритика'
    if unicodedata.category(chr(cp)).startswith('N'):
        return 'Числа'
    return 'Знаки та інші'


def build(args):
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out / 'fonts').mkdir(exist_ok=True)
    metas = []
    for family, directory in [('Nambli', args.nambli_dir), ('Comfortaa', args.comfortaa_dir / 'static')]:
        for path in sorted(directory.glob('*.ttf')):
            meta, glyphs = read_font(path, family)
            metas.append(meta)
            shutil.copy2(path, out / 'fonts' / path.name)
            dump(out / 'data' / (meta['id'] + '.js'), glyphs,
                 'window.COMPARISON_GLYPHS=window.COMPARISON_GLYPHS||{};window.COMPARISON_GLYPHS[' + json.dumps(meta['id']) + ']=')
    nmetas = [m for m in metas if m['family'] == 'Nambli']
    cmetas = [m for m in metas if m['family'] == 'Comfortaa']
    assert len(nmetas) == 12 and len(cmetas) == 5
    ncps = set.union(*(set(map(int, m['cmap'])) for m in nmetas))
    ccps = set.union(*(set(map(int, m['cmap'])) for m in cmetas))
    codepoints = sorted(ncps | ccps)
    records = [dict(cp=cp, char=chr(cp), name=unicodedata.name(chr(cp), 'UNNAMED'),
                    script=script_for(cp)) for cp in codepoints]
    vfpath = args.comfortaa_dir / 'Comfortaa-VariableFont_wght.ttf'
    vf = TTFont(vfpath)
    variable = {
        'filename': vfpath.name, 'version': vf['name'].getDebugName(5),
        'sha256': hashlib.sha256(vfpath.read_bytes()).hexdigest(),
        'glyphCount': len(vf.getGlyphOrder()), 'encodedCharacters': len(vf.getBestCmap()),
        'axes': [{'tag': a.axisTag, 'min': a.minValue, 'default': a.defaultValue, 'max': a.maxValue} for a in vf['fvar'].axes],
        'instances': [{'name': vf['name'].getDebugName(i.subfamilyNameID), 'coordinates': i.coordinates} for i in vf['fvar'].instances],
    }
    shutil.copy2(vfpath, out / 'fonts' / vfpath.name)
    shutil.copy2(args.comfortaa_dir / 'OFL.txt', out / 'fonts' / 'Comfortaa-OFL.txt')
    shutil.copy2(args.nambli_dir.parent / 'OFL.txt', out / 'fonts' / 'Nambli-OFL.txt')
    inventory = {'date': '2026-11-20', 'nambliLabel': args.nambli_label,
                 'counts': {'nambli': len(ncps), 'comfortaa': len(ccps), 'common': len(ncps & ccps),
                            'nambliOnly': len(ncps - ccps), 'comfortaaOnly': len(ccps - ncps), 'union': len(codepoints)},
                 'faces': metas, 'variable': variable, 'characters': records,
                 'sources': ['https://raw.githubusercontent.com/google/fonts/main/ofl/comfortaa/METADATA.pb',
                             'https://github.com/googlefonts/comfortaa/tree/main/fonts/TTF',
                             'https://github.com/googlefonts/comfortaa/tree/main/fonts/variable']}
    dump(out / 'inventory.json', inventory)
    dump(out / 'data' / 'index.js', inventory, 'window.COMPARISON_INDEX=')
    styles = '\n'.join("@font-face{font-family:'" + m['id'] + "';src:url('fonts/" + m['filename'] + "');font-weight:normal;font-style:normal;font-display:block;}" for m in metas)
    (out / 'Nambli-Comfortaa-Comparison.html').write_text(PAGE.replace('__FONT_STYLES__', styles), encoding='utf-8', newline='\n')
    (out / 'app.js').write_text(APP, encoding='utf-8', newline='\n')
    print(json.dumps({'output': str(out), 'counts': inventory['counts'], 'faces': len(metas), 'variable': variable}, ensure_ascii=False))


PAGE = r'''<!doctype html>
<html lang="uk"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Nambli × Comfortaa — атлас порівняння</title>
<style>
__FONT_STYLES__
:root{--ink:#29243c;--muted:#716b82;--line:#ded9ed;--paper:#f7f5fc;--n:#7057e8;--c:#008879}*{box-sizing:border-box}body{margin:0;color:var(--ink);background:var(--paper);font:15px/1.5 system-ui,sans-serif}button,input,select,textarea{font:inherit;color:inherit}button,select,input,textarea{border:1px solid var(--line);border-radius:9px;background:#fff;padding:9px 12px}button{cursor:pointer}button:hover{border-color:var(--n)}button:disabled{opacity:.4;cursor:default}button.primary{background:var(--n);color:white;border-color:var(--n)}a{color:#543ccc}header,main{max-width:1480px;margin:auto;padding:30px 38px}header{padding-bottom:15px}.eyebrow{font-size:12px;letter-spacing:.12em;color:var(--n);font-weight:750;text-transform:uppercase}h1{font-size:clamp(30px,4vw,52px);letter-spacing:-.04em;line-height:1.1;margin:10px 0 16px}h2{font-size:24px;letter-spacing:-.025em}p{margin:8px 0}.muted{color:var(--muted)}.lead{max-width:970px;font-size:17px}.stats{display:flex;gap:10px;flex-wrap:wrap;margin:22px 0}.stat{padding:12px 18px;background:white;border:1px solid var(--line);border-radius:12px}.stat b{display:block;font-size:25px;line-height:1.2}.stat small{color:var(--muted)}.tools{position:sticky;top:0;z-index:10;background:rgba(247,245,252,.97);padding:15px 0;border-bottom:1px solid var(--line);display:flex;gap:12px;flex-wrap:wrap;align-items:end}label.field{display:flex;flex-direction:column;gap:4px;font-size:12px;color:var(--muted)}label.field select,label.field input{font-size:14px;color:var(--ink)}#search{width:260px}.note{padding:12px 16px;border-left:3px solid var(--n);background:#efebfc;margin:17px 0;border-radius:0 9px 9px 0}.legend{display:flex;gap:18px;align-items:center;margin:12px 0}.dot{width:10px;height:10px;border-radius:50%;display:inline-block;margin-right:6px}.dot.n{background:var(--n)}.dot.c{background:var(--c)}.toolbarline{display:flex;align-items:center;justify-content:space-between;gap:16px;margin:18px 0}.pages{display:flex;gap:8px;align-items:center}.grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px}.card{padding:15px;text-align:left;background:white;border:1px solid var(--line);border-radius:15px;min-width:0;transition:border-color .15s}.card:hover{border-color:var(--n);box-shadow:0 4px 16px #58458813}.cardhead{display:flex;justify-content:space-between;gap:7px;font-size:12px;color:var(--muted)}.cardhead b{color:var(--ink)}.glyphrow{display:grid;grid-template-columns:1fr 1fr;gap:8px}.glyphcell{min-width:0}.glyphcell svg{width:100%;height:140px;display:block}.familylabel{font-size:11px;color:var(--muted);text-align:center}.glyphname{font-size:11px;color:var(--muted);word-break:break-word;min-height:32px}.cardname{font-size:10px;color:var(--muted);letter-spacing:.025em;margin-top:8px;overflow-wrap:anywhere}.missing{display:flex;align-items:center;justify-content:center;min-height:140px;color:#9a6973;font-size:12px;text-align:center;border-radius:8px;background:#fff7f7}.badge{font-size:10px;padding:2px 5px;border-radius:5px;background:#f2effa;white-space:nowrap}.empty{padding:45px;text-align:center;color:var(--muted)}details{border:1px solid var(--line);border-radius:12px;padding:16px 20px;background:#fff;margin:18px 0}summary{cursor:pointer;font-weight:650}.tablewrap{overflow:auto}table{border-collapse:collapse;width:100%;font-size:13px;margin-top:12px}th,td{text-align:left;border-bottom:1px solid var(--line);padding:8px}footer{color:var(--muted);font-size:12px;padding:30px 0}textarea{width:100%;min-height:80px;resize:vertical}.proofs{display:grid;grid-template-columns:1fr 1fr;gap:20px}.proofbox{overflow-wrap:anywhere;min-height:130px;padding:15px;border:1px solid var(--line);border-radius:12px;font-synthesis:none}.prooftext{font-size:42px;line-height:1.5}.proofmissing{font:12px system-ui,sans-serif;background:#fff0f2;color:#93465c;padding:2px;display:inline-block;vertical-align:middle}.prooflabel{font:12px system-ui,sans-serif;color:var(--muted)}dialog{width:min(1480px,97vw);max-height:96vh;border:1px solid var(--line);border-radius:18px;padding:20px;background:#fff;color:var(--ink)}dialog::backdrop{background:#1710239c;backdrop-filter:blur(2px)}.dialogtop{display:flex;align-items:center;gap:15px;justify-content:space-between}.dialogtop h2{margin:0}.inspectorcontrols{display:flex;gap:10px;flex-wrap:wrap;align-items:center;padding:12px 0}.inspectorcontrols label{font-size:12px}.inspectorcontrols select{padding:7px}#inspectCanvas{width:100%;height:55vh;min-height:320px;border:1px solid var(--line);background:#fbfafc;touch-action:none;cursor:grab;display:block}#inspectCanvas:active{cursor:grabbing}.metrics{font-size:12px;color:var(--muted);display:flex;gap:28px;flex-wrap:wrap;margin:10px 0}.method{font-size:12px;color:var(--muted);max-width:1100px}#loadstate{color:var(--muted);font-size:13px}#unencodedNote{display:none}.check{display:flex;gap:6px;align-items:center}#charJump{width:80px}.callouts{display:flex;gap:7px;flex-wrap:wrap;margin:14px 0}.callouts button{padding:6px 10px}#fontLoadError{color:#9a3553}#dialogName{max-width:900px;overflow-wrap:anywhere;font-size:20px}@media(max-width:1100px){.grid{grid-template-columns:repeat(3,minmax(0,1fr))}}@media(max-width:800px){header,main{padding:20px}.grid{grid-template-columns:repeat(2,minmax(0,1fr))}.proofs{grid-template-columns:1fr}.tools{position:static}#search{width:100%}h1{font-size:36px}}@media(max-width:460px){.grid{grid-template-columns:1fr}.glyphcell svg{height:170px}.toolbarline{display:block}.pages{margin-top:8px}}@media print{.tools,.pages,dialog,.callouts{display:none}body{background:white}.grid{grid-template-columns:repeat(3,1fr)}.card{break-inside:avoid}header,main{padding:10px}}
</style>
<header><div class="eyebrow">Nambli · Студія форми · 20.11.2026</div><h1>Поруч. Поверх. Зблизька.</h1><p class="lead">Повний атлас <b id="versionLabel">Nambli</b> та <b>Comfortaa 3.105</b>. Порівняй кожен символ, відкрий справжні векторні контури та роздивись стики до 6400% — без пікселізації та підміни відсутніх знаків.</p><div class="stats" id="stats"></div><p class="muted">Фіолетовий — Nambli. Зелений — Comfortaa. Обидва шрифти за замовчуванням мають однаковий кегль, базову лінію та масштаб em; їхню видиму висоту не вирівняно штучно.</p></header>
<main>
<div class="tools"><label class="field">Nambli<select id="nface"></select></label><label class="field">Comfortaa<select id="cface"><option value="auto">Відповідна вага і стиль</option></select></label><label class="field">Набір<select id="kind"><option value="unicode">Усі Unicode-символи</option><option value="unencoded">Гліфи без Unicode</option></select></label><label class="field">Наявність<select id="coverage"><option value="all">Усі</option><option value="common">Є в обох</option><option value="nonly">Лише Nambli</option><option value="conly">Лише Comfortaa</option></select></label><label class="field">Писемність<select id="script"><option value="all">Усі писемності</option></select></label><label class="field">Пошук<input id="search" placeholder="m, Я, U+03B1, alpha, назва гліфа" autocomplete="off"></label></div>
<div id="pairNote" class="note"></div><div id="unencodedNote" class="note">Гліфи без Unicode показано окремо для кожного шрифту. Схожа назва не доводить однакове призначення: автоматичних пар між такими гліфами немає. Тут є альтернативи, лігатури й службові форми.</div>
<div class="callouts"><span class="muted">Придивитися:</span><button data-focus="m">m</button><button data-focus="n">n</button><button data-focus="a">a</button><button data-focus="b">b</button><button data-focus="e">e</button><button data-focus="Я">Я</button><button data-focus="@">@</button><button data-focus="Ľ">Ľ</button><button id="resetFilters">Скинути фільтри</button></div>
<div class="toolbarline"><div><b id="resultCount"></b><div id="loadstate" aria-live="polite"></div></div><div class="pages"><button id="prevPage" aria-label="Попередня сторінка">←</button><span id="pageLabel"></span><button id="nextPage" aria-label="Наступна сторінка">→</button><label class="field">На сторінці<select id="pageSize"><option>48</option><option>96</option><option>192</option><option value="99999">Усі</option></select></label></div></div>
<div id="grid" class="grid"></div>
<details open><summary>Ритм у словах — перевіряти після збільшення</summary><p class="muted">Контури — для точності. Слова в робочому розмірі — для ваги, ритму та читабельності. Тут використовуються справжні TTF, без штучного жирного або курсиву.</p><textarea id="proofInput" spellcheck="false">minimum moon nambli · amnnm · круглі форми · Ελληνικά</textarea><label>Кегль <input id="proofSize" type="range" min="12" max="100" value="42"> <span id="proofSizeLabel">42 px</span></label><div class="proofs"><div class="proofbox"><div class="prooflabel" id="nprooflabel"></div><div class="prooftext" id="nproof"></div></div><div class="proofbox"><div class="prooflabel" id="cprooflabel"></div><div class="prooftext" id="cproof"></div></div></div><p class="method">Якщо знак відсутній, показується його код у рожевій рамці, а не системний шрифт. Поділ біля відсутнього знака може перервати формування лігатур; слова без пропусків формуються як цілі фрагменти. <span id="fontLoadError"></span></p></details>
<details><summary>Скільки накреслень і символів насправді?</summary><p><b>Nambli:</b> 6 ваг × пряме та курсивне = 12 накреслень. <b>Comfortaa:</b> 5 прямих ваг (300–700). Шостий файл — variable font з плавною віссю ваги, а не шосте накреслення. У ньому ті самі п'ять іменованих позицій, плюс проміжні значення.</p><p>У перевіреній офіційній поставці Comfortaa немає курсивів та ExtraBold 800. Вибір відповідної пари чесно покаже їхню відсутність. Можна вручну обрати іншу пряму вагу, але це буде явно позначено.</p><div class="tablewrap"><table><thead><tr><th>Файл</th><th>Версія</th><th>Unicode</th><th>Гліфи</th><th>Вага</th><th>Стиль</th></tr></thead><tbody id="inventoryTable"></tbody></table></div><p><b>Окремо перевірено актуальний файл Google Fonts:</b> він теж має версію 3.105 та 850 Unicode-символів, але <b>874 гліфи</b>. Порівняно з твоїм variable-файлом додано не закодований окремо <code>tonos.case</code>. Усі 850 контурів закодованих символів при стандартній вазі 400 збігаються; це не додатковий алфавіт або накреслення. <a href="current-google-fonts-inventory.json">Звіт і SHA-256 офіційного файлу</a>.</p><p class="method">Unicode-символ — адреса в cmap. Гліф — конкретний малюнок, також альтернативний, лігатурний або службовий. Тому ці числа різні. Рахується найкраща Unicode cmap з фактичних локальних файлів; не кількість мов і не кількість лише літер.</p><p>Офіційні джерела, перевірені 20.11.2026: <a href="https://raw.githubusercontent.com/google/fonts/main/ofl/comfortaa/METADATA.pb">Google Fonts METADATA</a> · <a href="https://github.com/googlefonts/comfortaa/tree/main/fonts/TTF">п'ять статичних TTF</a> · <a href="https://github.com/googlefonts/comfortaa/tree/main/fonts/variable">variable</a>. Ця сторінка показує надані тобою файли 3.105, а не неперевірені сторонні переробки.</p></details>
<details><summary>Як користуватися мікроскопом контурів</summary><ol><li>Натисни на картку. Порівняй силуети поруч, потім увімкни накладання.</li><li>Збільшуй до 400–1600% для стиків, до 3200–6400% для вузлів. Перетягуй полотно мишею; колесо змінює масштаб.</li><li>Увімкни вузли: заповнені кружечки — on-curve, порожні — off-curve. Лінії — контрольні багатокутники TrueType; між послідовними off-curve можуть бути неявні on-curve точки.</li><li>Перевір безперервність дотичної, нерівномірну кривину, зайву темряву в місці з'єднання та «провали» товщини. Вигляд контрольного багатокутника сам по собі не означає дефект.</li><li>Повернись до 100%, слів у 16–48 px і друкованого пробника. Те, що видно лише при 6400%, не завжди має візуальне значення.</li></ol><p class="method">SVG взято безпосередньо з TTF через fontTools. Контури не перемальовані. Оптична корекція чи копіювання форм Comfortaa не застосовуються. Режим однакової x-висоти масштабує всю Comfortaa і позначений окремо; це допомога в порівнянні, не зміна шрифту.</p></details>
<footer><a href="../design-guide/Nambli-Design-Guide.html">Навчальні матеріали й методика перевірки</a> · Повністю локальна сторінка. Збережи поруч папки <code>data</code> та <code>fonts</code>. <a href="inventory.json">Повний інвентар і SHA-256</a> · <a href="fonts/Nambli-OFL.txt">Nambli OFL</a> · <a href="fonts/Comfortaa-OFL.txt">Comfortaa OFL</a>. Файли Comfortaa незмінені; права та Reserved Font Name збережені.</footer>
</main>
<dialog id="inspector"><div class="dialogtop"><h2 id="dialogName"></h2><button id="closeDialog" aria-label="Закрити інспектор">✕</button></div><div class="inspectorcontrols"><label>Режим <select id="viewMode"><option value="side">Поруч</option><option value="overlay">Накладання</option><option value="n">Лише Nambli</option><option value="c">Лише Comfortaa</option></select></label><label>Масштаб <select id="zoom"><option>100</option><option>200</option><option>400</option><option>800</option><option>1600</option><option>3200</option><option>6400</option></select> %</label><label class="check"><input type="checkbox" id="nodes">Вузли та контрольні лінії</label><label class="check"><input type="checkbox" id="guides" checked>Базова лінія / x-висота</label><label class="check"><input type="checkbox" id="normalize">Однакова x-висота</label><label class="check"><input type="checkbox" id="wire">Лише контур</label><button id="resetView">Умістити</button><button id="previousGlyph">← Символ</button><button id="nextGlyph">Символ →</button></div><div class="legend"><span><i class="dot n"></i>Nambli</span><span><i class="dot c"></i>Comfortaa</span><span id="zoomHint" class="muted"></span></div><svg id="inspectCanvas" xmlns="http://www.w3.org/2000/svg" aria-label="Збільшені векторні контури"></svg><div id="metrics" class="metrics"></div><p class="method">Перетягування — панорама; колесо — масштаб. Нульова базова лінія спільна. Початок кожного гліфа збережено: накладання не маскує різницю в бокових відступах чи ширині. На збільшенні вузли можуть виходити за видиму область — пересунь полотно.</p></dialog>
<script src="data/index.js"></script><script src="app.js"></script></html>'''


APP = r'''(()=>{'use strict';
const D=window.COMPARISON_INDEX, $=id=>document.getElementById(id), NS='http://www.w3.org/2000/svg';
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const nf=D.faces.filter(x=>x.family==='Nambli').sort((a,b)=>a.weight-b.weight||a.italic-b.italic), cf=D.faces.filter(x=>x.family==='Comfortaa').sort((a,b)=>a.weight-b.weight);
const label=f=>f?`${f.family} ${f.style} · ${f.weight}${f.italic?' · курсив':''}`:'Немає відповідного накреслення';
const code=cp=>'U+'+Number(cp).toString(16).toUpperCase().padStart(4,'0');
let n=nf.find(f=>f.weight===400&&!f.italic),c=cf.find(f=>f.weight===400),records=[],page=0,selected=null,loadToken=0;
let baseBox={x:-150,y:-1100,w:2500,h:1450},camera={...baseBox},zoom=100,drag=null;
$('versionLabel').textContent=D.nambliLabel;
$('stats').innerHTML=[['Nambli',D.counts.nambli],['Comfortaa',D.counts.comfortaa],['Спільних',D.counts.common],['Лише Nambli',D.counts.nambliOnly],['Лише Comfortaa',D.counts.comfortaaOnly],['Усі різні Unicode',D.counts.union]].map(([s,v])=>`<div class="stat"><b>${v}</b><small>${s}</small></div>`).join('');
$('nface').innerHTML=nf.map(f=>`<option value="${f.id}">${esc(label(f))}</option>`).join('');$('nface').value=n.id;
$('cface').insertAdjacentHTML('beforeend',cf.map(f=>`<option value="${f.id}">${esc(label(f))}</option>`).join(''));
$('script').insertAdjacentHTML('beforeend',[...new Set(D.characters.map(x=>x.script))].map(s=>`<option>${esc(s)}</option>`).join(''));
$('inventoryTable').innerHTML=D.faces.map(f=>`<tr><td>${esc(f.filename)}</td><td>${esc(f.version)}</td><td>${f.encodedCharacters}</td><td>${f.glyphCount}</td><td>${f.weight}</td><td>${f.italic?'Курсив':'Пряме'}</td></tr>`).join('')+`<tr><td>${esc(D.variable.filename)}</td><td>${esc(D.variable.version)}</td><td>${D.variable.encodedCharacters}</td><td>${D.variable.glyphCount}</td><td>300–700</td><td>Пряме variable</td></tr>`;
function loadFace(f){if(!f)return Promise.resolve();if(window.COMPARISON_GLYPHS?.[f.id])return Promise.resolve();return new Promise((resolve,reject)=>{const s=document.createElement('script');s.src='data/'+f.id+'.js';s.onload=resolve;s.onerror=()=>reject(Error('Не вдалося завантажити '+s.src));document.head.append(s);});}
function glyph(f,r){if(!f||!r)return null;const name=r.cp!==undefined?f.cmap[r.cp]:(r.family===f.family?r.glyph:null);return name&&window.COMPARISON_GLYPHS?.[f.id]?.[name]?{...window.COMPARISON_GLYPHS[f.id][name],name}:null;}
function factors(){return [1000/n.upm,c?(1000/c.upm)*($('normalize').checked?(n.xHeight/n.upm)/(c.xHeight/c.upm):1):1];}
function scaleBounds(g,s){return g?.b?[g.b[0]*s,g.b[1]*s,g.b[2]*s,g.b[3]*s]:null;}
function recordBounds(r){const gn=glyph(n,r),gc=glyph(c,r);const bs=[scaleBounds(gn,1000/n.upm),scaleBounds(gc,c?1000/c.upm:1)].filter(Boolean);return {x:Math.min(-120,...bs.map(b=>b[0]-80)),right:Math.max(900,...bs.map(b=>b[2]+80)),top:Math.max(900,...bs.map(b=>b[3]+100)),bottom:Math.min(-240,...bs.map(b=>b[1]-80))};}
function smallSVG(g,f,b,color){if(!g)return '<div class="missing">Символ відсутній</div>';const vb=[b.x,-b.top,b.right-b.x,b.top-b.bottom].join(' ');const s=1000/f.upm;return `<svg viewBox="${vb}" role="img" aria-label="${esc(f.family+' '+g.name)}"><path d="M${b.x} 0H${b.right}" fill="none" stroke="#e2deeb" stroke-width="4" stroke-dasharray="14 12"/><g transform="scale(${s},${-s})"><path d="${g.d}" fill="${color}"/></g>${g.d?'':`<text x="${(b.x+b.right)/2}" y="-250" text-anchor="middle" font-size="55" fill="#948a9d">Без видимого контуру</text>`}</svg>`;}
function displayName(r){return r.cp!==undefined?code(r.cp)+' · '+r.name:r.family+' · '+r.glyph;}
function scope(r){const a=!!glyph(n,r),b=!!glyph(c,r);return a&&b?'common':a?'nonly':b?'conly':'none';}
function getRecords(){let rows=$('kind').value==='unicode'?D.characters:[...n.unencoded.map(glyph=>({family:'Nambli',glyph,name:glyph,script:'Гліфи без Unicode'})),...(c?c.unencoded.map(glyph=>({family:'Comfortaa',glyph,name:glyph,script:'Гліфи без Unicode'})):[])];const q=$('search').value.trim().toLowerCase(),cov=$('coverage').value,script=$('script').value;return rows.filter(r=>{const nameN=r.cp!==undefined?n.cmap[r.cp]||'':r.glyph,nameC=r.cp!==undefined?c?.cmap[r.cp]||'':r.glyph;return(cov==='all'||scope(r)===cov)&&(script==='all'||r.script===script)&&(!q||([...q].length===1?r.char?.toLowerCase()===q:(r.name.toLowerCase().includes(q)||nameN.toLowerCase().includes(q)||nameC.toLowerCase().includes(q)||(r.cp!==undefined&&code(r.cp).toLowerCase().includes(q)))));});}
function render(){records=getRecords();const size=Number($('pageSize').value),pages=Math.max(1,Math.ceil(records.length/size));page=Math.min(page,pages-1);$('resultCount').textContent=`${records.length} ${$('kind').value==='unicode'?'Unicode-символів':'гліфів без Unicode'} · ${label(n)} / ${c?c.style:'немає пари'}`;$('pageLabel').textContent=`${page+1} / ${pages}`;$('prevPage').disabled=page===0;$('nextPage').disabled=page>=pages-1;$('grid').innerHTML='';const section=records.slice(page*size,(page+1)*size);if(!section.length){$('grid').innerHTML='<div class="empty">За цими фільтрами символів немає.</div>';return;}const frag=document.createDocumentFragment();for(const r of section){const b=recordBounds(r),gn=glyph(n,r),gc=glyph(c,r),button=document.createElement('button');button.className='card';button.setAttribute('aria-label','Відкрити '+displayName(r));button.innerHTML=`<div class="cardhead"><b>${r.cp!==undefined?code(r.cp):esc(r.family)}</b><span class="badge">${r.script}</span></div><div class="glyphrow"><div class="glyphcell">${smallSVG(gn,n,b,'#7057e8')}<div class="familylabel">Nambli</div><div class="glyphname">${esc(gn?.name||'—')}</div></div><div class="glyphcell">${smallSVG(gc,c,b,'#008879')}<div class="familylabel">Comfortaa</div><div class="glyphname">${esc(gc?.name||'—')}</div></div></div><div class="cardname">${esc(r.name)}</div>`;button.onclick=()=>openInspector(r);frag.append(button);}$('grid').append(frag);}
async function changeFaces(){const token=++loadToken;n=nf.find(f=>f.id===$('nface').value);c=$('cface').value==='auto'?cf.find(f=>f.weight===n.weight&&f.italic===n.italic):cf.find(f=>f.id===$('cface').value);$('loadstate').textContent='Завантаження точних контурів…';$('pairNote').textContent=!c?'У Comfortaa немає такого накреслення. Справа позначено відсутність, без штучного курсиву або жирності. Обери іншу Comfortaa вручну для порівняння різних стилів.':c.weight!==n.weight||c.italic!==n.italic?`Порівнюються різні накреслення: ${label(n)} та ${label(c)}. Це явний ручний вибір, не рівнозначна пара.`:`Пара: ${label(n)} та ${label(c)}. Однакове число ваги не гарантує однакової видимої товщини.`;try{await Promise.all([loadFace(n),loadFace(c)]);if(token!==loadToken)return;page=0;render();proof();if(selected&&$('inspector').open)drawInspector(true);$('loadstate').textContent='Контури готові. Натисни картку для детального перегляду.';}catch(e){$('loadstate').textContent=e.message;}}
function proofFor(f,target){const el=$(target);el.innerHTML='';if(!f){el.textContent='Відповідного накреслення немає.';return;}let run='';const flush=()=>{if(run){const span=document.createElement('span');span.style.fontFamily=`'${f.id}'`;span.style.fontSynthesis='none';span.textContent=run;el.append(span);run='';}};for(const ch of $('proofInput').value){if(ch==='\n'||f.cmap[ch.codePointAt(0)])run+=ch;else{flush();const missing=document.createElement('span');missing.className='proofmissing';missing.textContent=code(ch.codePointAt(0));missing.title='Відсутній символ '+ch;el.append(missing);}}flush();el.style.fontSize=$('proofSize').value+'px';document.fonts.load(`42px '${f.id}'`).then(fonts=>{if(!fonts.length)$('fontLoadError').textContent='Файл шрифту недоступний; векторні картки залишаються достовірними.';}).catch(()=>$('fontLoadError').textContent='Не вдалося завантажити TTF для текстового пробника.');}
function proof(){$('nprooflabel').textContent=label(n);$('cprooflabel').textContent=label(c);$('proofSizeLabel').textContent=$('proofSize').value+' px';proofFor(n,'nproof');proofFor(c,'cproof');}
function el(tag,attrs={},parent=$('inspectCanvas')){const node=document.createElementNS(NS,tag);for(const [k,v]of Object.entries(attrs))node.setAttribute(k,v);parent.append(node);return node;}
function openInspector(r){selected=r;$('dialogName').textContent=displayName(r);$('inspector').showModal();drawInspector(true);}
function setCamera(){const svg=$('inspectCanvas');svg.setAttribute('viewBox',[camera.x,camera.y,camera.w,camera.h].join(' '));$('zoomHint').textContent=zoom+'% · '+($('normalize').checked?'x-висоту Comfortaa вирівняно':'однаковий em');}
function drawInspector(reset=false){if(!selected)return;const svg=$('inspectCanvas');svg.innerHTML='';const gn=glyph(n,selected),gc=glyph(c,selected),mode=$('viewMode').value,[sn,sc]=factors();const a=scaleBounds(gn,sn),b=scaleBounds(gc,sc);const gap=mode==='side'?Math.max(1000,(gn?.w||800)*sn+220):0;const visible=[mode!=='c'&&a?{b:a,x:0}:null,mode!=='n'&&b?{b:b,x:gap}:null].filter(Boolean);const left=Math.min(-130,...visible.map(q=>q.b[0]+q.x-120)),right=Math.max(mode==='side'?gap+900:900,...visible.map(q=>q.b[2]+q.x+140)),top=Math.max(850,...visible.map(q=>q.b[3]+120)),bottom=Math.min(-220,...visible.map(q=>q.b[1]-100));baseBox={x:left,y:-top,w:right-left,h:top-bottom};const boundsRect=svg.getBoundingClientRect(),aspect=boundsRect.width/boundsRect.height;if(baseBox.w/baseBox.h<aspect){const w=baseBox.h*aspect;baseBox.x-=(w-baseBox.w)/2;baseBox.w=w;}else{const h=baseBox.w/aspect;baseBox.y-=(h-baseBox.h)/2;baseBox.h=h;}if(reset){zoom=100;$('zoom').value='100';camera={...baseBox};}setCamera();const radius=camera.w/650;
function drawOne(g,f,s,x,color,caption){if(!f||!g){if(mode==='side'||mode===(caption==='Nambli'?'n':'c')){const t=el('text',{x:x+350,y:-350,'font-size':35,fill:'#9a6973','text-anchor':'middle'});t.textContent=caption+': символ відсутній';}return;}if($('guides').checked){for(const [y,l]of [[0,'baseline'],[f.xHeight||0,'x-height']]){el('line',{x1:x-100,x2:x+Math.max(g.w*s+120,900),y1:-y*s,y2:-y*s,stroke:color,'stroke-width':1,'stroke-dasharray':'7 5','vector-effect':'non-scaling-stroke',opacity:.4});}el('line',{x1:x,x2:x,y1:200,y2:-1000,stroke:color,'stroke-width':1,'vector-effect':'non-scaling-stroke',opacity:.15});el('line',{x1:x+g.w*s,x2:x+g.w*s,y1:200,y2:-1000,stroke:color,'stroke-width':1,'vector-effect':'non-scaling-stroke',opacity:.15});}const group=el('g',{transform:`translate(${x},0) scale(${s},${-s})`});el('path',{d:g.d,fill:$('wire').checked?'none':color,stroke:$('wire').checked?color:'none','stroke-width':1,'vector-effect':'non-scaling-stroke',opacity:mode==='overlay'?.62:1},group);if($('nodes').checked){let start=0;for(const end of g.e){const pts=g.p.slice(start,end+1);el('polyline',{points:pts.concat(pts.length?[pts[0]]:[]).map(p=>p[0]+','+p[1]).join(' '),fill:'none',stroke:color,'stroke-width':.65,'vector-effect':'non-scaling-stroke',opacity:.6},group);start=end+1;}for(const [px,py,on]of g.p)el('circle',{cx:px,cy:py,r:radius/s,fill:on?color:'#fff',stroke:color,'stroke-width':1,'vector-effect':'non-scaling-stroke'},group);}}
if(mode!=='c')drawOne(gn,n,sn,0,'#7057e8','Nambli');if(mode!=='n')drawOne(gc,c,sc,gap,'#008879','Comfortaa');$('metrics').innerHTML=[['Nambli',n,gn],['Comfortaa',c,gc]].map(([name,f,g])=>`<span><b>${name}</b> ${g?esc(g.name)+' · advance '+g.w+' · '+g.p.length+' вузлів · UPM '+f.upm+' · x-height '+f.xHeight:'відсутній'}</span>`).join('');$('previousGlyph').disabled=records.indexOf(selected)<=0;$('nextGlyph').disabled=records.indexOf(selected)>=records.length-1;}
function zoomTo(next,point=null){next=Math.max(100,Math.min(6400,next));const px=point?.x??.5,py=point?.y??.5;const ax=camera.x+camera.w*px,ay=camera.y+camera.h*py;zoom=next;camera.w=baseBox.w*100/zoom;camera.h=baseBox.h*100/zoom;camera.x=ax-camera.w*px;camera.y=ay-camera.h*py;$('zoom').value=String(next);drawInspector(false);}
$('inspectCanvas').addEventListener('pointerdown',e=>{drag={x:e.clientX,y:e.clientY,cx:camera.x,cy:camera.y};e.currentTarget.setPointerCapture(e.pointerId);});$('inspectCanvas').addEventListener('pointermove',e=>{if(!drag)return;const box=e.currentTarget.getBoundingClientRect();camera.x=drag.cx-(e.clientX-drag.x)/box.width*camera.w;camera.y=drag.cy-(e.clientY-drag.y)/box.height*camera.h;setCamera();});$('inspectCanvas').addEventListener('pointerup',()=>drag=null);$('inspectCanvas').addEventListener('pointercancel',()=>drag=null);$('inspectCanvas').addEventListener('wheel',e=>{e.preventDefault();const opts=[100,200,400,800,1600,3200,6400],i=opts.indexOf(zoom),box=e.currentTarget.getBoundingClientRect();zoomTo(opts[Math.max(0,Math.min(opts.length-1,i+(e.deltaY<0?1:-1)))],{x:(e.clientX-box.left)/box.width,y:(e.clientY-box.top)/box.height});},{passive:false});
$('zoom').onchange=()=>zoomTo(Number($('zoom').value));for(const id of ['viewMode','normalize'])$(id).onchange=()=>drawInspector(true);for(const id of ['nodes','guides','wire'])$(id).onchange=()=>drawInspector(false);$('resetView').onclick=()=>drawInspector(true);$('closeDialog').onclick=()=>$('inspector').close();$('previousGlyph').onclick=()=>{const i=records.indexOf(selected);if(i>0){selected=records[i-1];$('dialogName').textContent=displayName(selected);drawInspector(true);}};$('nextGlyph').onclick=()=>{const i=records.indexOf(selected);if(i<records.length-1){selected=records[i+1];$('dialogName').textContent=displayName(selected);drawInspector(true);}};
$('nface').onchange=changeFaces;$('cface').onchange=changeFaces;for(const id of ['kind','coverage','script','pageSize'])$(id).onchange=()=>{if(id==='kind'){$('unencodedNote').style.display=$('kind').value==='unencoded'?'block':'none';$('script').value='all';$('script').disabled=$('kind').value==='unencoded';}page=0;render();};$('search').oninput=()=>{page=0;render();};$('prevPage').onclick=()=>{page--;render();};$('nextPage').onclick=()=>{page++;render();};$('proofInput').oninput=proof;$('proofSize').oninput=proof;$('resetFilters').onclick=()=>{$('search').value='';$('coverage').value='all';$('script').value='all';$('kind').value='unicode';$('script').disabled=false;$('unencodedNote').style.display='none';page=0;render();};document.querySelectorAll('[data-focus]').forEach(button=>button.onclick=()=>{$('search').value=button.dataset.focus;$('coverage').value='all';$('script').value='all';$('kind').value='unicode';$('script').disabled=false;page=0;render();const r=records.find(r=>r.char===button.dataset.focus);if(r)openInspector(r);});
changeFaces();
})();'''


if __name__ == '__main__':
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser()
    parser.add_argument('--nambli-dir', type=Path, default=root / 'fonts/candidates/1.003/ttf')
    parser.add_argument('--nambli-label', default='Nambli 1.003')
    parser.add_argument('--comfortaa-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=root / 'documentation/review/comfortaa-comparison')
    build(parser.parse_args())
