window.MathJax = {
  loader: {load: ['ui/safe']},
  tex: {packages: ['base', 'ams', 'newcommand', 'noundefined'], inlineMath: [['\\(', '\\)']], displayMath: [['\\[', '\\]']], maxBuffer: 20000, maxMacros: 1000},
  svg: {fontCache: 'local'},
  options: {enableMenu: false, safeOptions: {allow: {URLs: 'none', classes: 'none', cssIDs: 'none', styles: 'none'}}},
  startup: {typeset: false}
};
