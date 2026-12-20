const fs=require('node:fs')
const license=fs.readFileSync('node_modules/@zxing/library/LICENSE','utf8')
require('esbuild').buildSync({
  entryPoints:['barcode.js'],bundle:true,minify:true,legalComments:'inline',
  banner:{js:'/*! ZXing JS · bundled and minified for Pasal Sathi\n'+license+'\n*/'},
  outfile:'../outputs/barcode.js'
})
