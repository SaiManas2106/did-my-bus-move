// Run from the repository root after npm run build. Vite compiles the same
// sources in memory so local chunk names never become platform-specific pins.
import { readFileSync } from 'node:fs'
import { build } from 'vite'
import { checkAssets, checkExamples, checkHosting } from './audit.mjs'

const read=path=>JSON.parse(readFileSync(path,'utf8'))
const pins=read(new URL('./public.sha256.json',import.meta.url))
checkHosting(read('vercel.json'))
const {output}=await build({configFile:false,logLevel:'error',build:{write:false}})
const assets=checkAssets('.',pins,output)
const {comparisons,rows,reports}=checkExamples('.',pins)
console.log('Verified',assets,'compiled files and',Object.keys(pins).length,'reviewed public files.')
console.log(comparisons,'archived comparisons with',rows,'rows and',reports,'monitor replay report(s) passed the application readers.')
console.log('Offline static build checks passed. Live operation, passenger demand and hosting remain unverified.')
