"use strict";
window.MathJax = {
  loader: {load: ['ui/safe']},
  tex: {packages: ['base', 'ams'], maxBuffer: 20000, maxMacros: 1000},
  svg: {fontCache: 'local', mtextInheritFont: true, mtextFont: 'Tahoma, Arial, sans-serif'},
  options: {
    enableMenu: false,
    safeOptions: {allow: {URLs: 'none', classes: 'none', cssIDs: 'none', styles: 'none'}}
  },
  startup: {typeset: false}
};
