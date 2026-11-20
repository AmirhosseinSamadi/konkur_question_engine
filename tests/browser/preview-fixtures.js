(async () => {
  const root = document.createElement('section');
  root.className = 'rendered'; root.id = 'preview-test-fixtures';
  document.querySelector('main').append(root);
  const results = [];
  function check(ok, label) {if (!ok) throw Error(label); results.push(label);}
  function render(text, context) {
    const element = document.createElement('div'); root.append(element);
    KonkurPreview.render(text, element, context || {record: {images: []}, seenImages: new Set()});
    return element;
  }
  const fd = render('متن فارسی \\(r(X,Y,Z)\\) و (candidate key).\n\\(X\\to YZ\\)\n\\(YZ\\to X\\)');
  check(fd.dir === 'rtl', 'Persian prose RTL');
  check([...fd.querySelectorAll('bdi')].some(n => n.textContent === 'candidate key' && n.dir === 'ltr'), 'Latin phrase isolated LTR');
  check(fd.querySelector('.preview-dependencies') !== null, 'FD recognition is independent of question number');
  const multiline = '\\[\n\\begin{aligned}x&=1\\\\y&=2\\end{aligned}\n\\]';
  const math = render(multiline);
  check(math.querySelectorAll('.preview-math').length === 1 && math.querySelector('.preview-math').dataset.sourceMath === multiline, 'Multiline TeX remains a single unchanged unit');
  const literal = 'if (a < b && b > 0) {\n  print("<img src=x>");\n}\n\\(not math\\)';
  const code = KonkurPreview.code(literal); root.append(code);
  const inline = render('<p>متن <code>f(x) &lt; 2; \\(literal\\)</code></p>');
  check(code.textContent === literal && code.dir === 'ltr' && getComputedStyle(code).whiteSpace === 'pre', 'Synthetic code: literal LTR, whitespace and < > preserved');
  check(!code.querySelector('img') && !inline.querySelector('code mjx-container'), 'Code does not create HTML/math nodes');
  const refs = ['books/1404/q112-source.png', 'books/1404/q043-source.png', 'books/1404/page_03.png'];
  const context = {
    record: {images: refs}, seenImages: new Set(),
    imageRoles: {[refs[0]]: {role: 'source_reference'}, [refs[1]]: {role: 'content'}, [refs[2]]: {role: 'shared_passage'}}
  };
  const images = render(refs.map(ref => '<img src="' + ref + '" onerror="window.UNSAFE=true">').join('') + '<img src="' + refs[1] + '">', context);
  check(images.querySelectorAll('img').length === 2 && images.querySelectorAll('a').length === 1, 'Reference crop hidden; genuine content figure and shared page retained once');
  const again = render('<img src="' + refs[1] + '">', context);
  check(!again.querySelector('img'), 'Deduplicate across preview sections');
  const unknown = render('<img src="' + refs[1] + '">', {record: {images: [refs[1]]}, seenImages: new Set()});
  check(unknown.querySelector('img') !== null, 'Unclassified image defaults to content, not hidden');
  const hostile = render('<script>window.UNSAFE=true</script><iframe src="https://evil.invalid"></iframe><svg onload="window.UNSAFE=true"></svg><img src="https://evil.invalid/x"><b onclick="window.UNSAFE=true">safe</b><pre>\\(not math\\)</pre>');
  check(!hostile.querySelector('script,iframe,img,[onclick],[onload],svg script,svg foreignObject') && window.UNSAFE !== true, 'Active HTML, event handlers and external images removed');
  const english = render('<p>English reading <img src="' + refs[0] + '" alt="تصویر فارسی"></p>', {record: {images: [refs[0]]}, seenImages: new Set(), imageRoles: {[refs[0]]: {role: 'source_reference'}}});
  check(english.dir === 'ltr' && english.querySelector('p').dir === 'ltr', 'Image alt text does not change English prose direction');
  const shapes = render('<table><tr><td>cell</td></tr></table><svg viewBox="0 0 100 50" onload="window.UNSAFE=true"><rect x="1" y="2" width="90" height="40" fill="none" stroke="black" style="display:none"/><line x1="0" y1="0" x2="100" y2="50" href="https://evil.invalid"/><text x="5" y="20">A</text><foreignObject><p>bad</p></foreignObject></svg>');
  check(shapes.querySelector('td').textContent === 'cell' && shapes.querySelectorAll('svg rect,svg line,svg text').length === 3, 'Receiving-standard tables and SVG geometry preserved');
  check(!shapes.querySelector('[style],[onload],[href],foreignObject') && shapes.querySelector('svg').getAttribute('viewBox') === '0 0 100 50', 'SVG handlers, style, external href and foreign content stripped');
  await MathJax.typesetPromise([root]);
  check(!root.querySelector('[data-mml-node="merror"]'), 'Fixture formulas typeset without errors');
  check(!code.querySelector('mjx-container') && !inline.querySelector('code mjx-container'), 'Code skipped by MathJax after actual typesetting');
  return results;
})
