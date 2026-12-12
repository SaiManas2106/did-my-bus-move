import { ArrowRight, ArrowUpRight, ChevronDown, History } from 'lucide-react'
import { dateLabel, type Language } from './schedule.ts'
import replay from '../validation/releases/result.json'
import './releaseReview.css'

const method = 'https://github.com/SaiManas2106/did-my-bus-move/tree/main/validation/releases'
const archive = 'https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/'
const fileURL = (day:string)=>archive+day.slice(0,7).replace('-','/')+'/sweden-'+day.replaceAll('-','')+'.zip'

const words = {
  en:{
    title:'Archive checks · Line 150', to:'to', trip:'One scheduled trip',
    change:(date:string)=>'We replayed the files for the same travel date. The first file showing the earlier time at Karlskrona Kungsplan was dated '+date+'.',
    held:'Held', decision:'On 7 and 8 December the dates inside the files differed from their filenames. The monitor held both files and kept the last accepted version.',
    gap:'The archive index listed no file for 5 December when we checked.',
    limit:'The files cannot establish when the timetable was published or whether the bus ran.',
    headings:['File date','Inside file','Stop time','Accepted'],
    downloads:'File dates link to large national ZIP downloads.', method:'How we checked the files',
  },
  sv:{
    title:'Arkivkontroller · Linje 150', to:'till', trip:'En planerad tur',
    change:(date:string)=>'Vi granskade filerna för samma resdag. Den första filen med den tidigare tiden vid Karlskrona Kungsplan var daterad '+date+'.',
    held:'Pausad', decision:'Den 7 och 8 december skilde sig datumen i filerna från datumen i filnamnen. Bevakningen lade båda filerna åt sidan och behöll den senast godkända versionen.',
    gap:'Arkivet listade ingen fil för den 5 december när vi kontrollerade det.',
    limit:'Filerna visar varken när tidtabellen publicerades eller om bussen körde.',
    headings:['Fildatum','I filen','Tid','Godkänd'],
    downloads:'Fildatumen länkar till stora ZIP-filer för hela Sverige.', method:'Så kontrollerade vi filerna',
  },
}

export default function ReleaseReview({lang}:{lang:Language}) {
  const t = words[lang]
  const date = new Intl.DateTimeFormat(lang==='en'?'en-GB':'sv-SE',{day:'numeric', month:'short',timeZone:'UTC'})
  const short = (day:string)=>date.format(new Date(day)).replace(/\.$/,'')
  const first = replay.events[0]
  const change = replay.events.find(e=>e.status==='updated' && e.time && e.time!==first.time)
  return <details className="release-review">
    <summary>
      <History size={21} aria-hidden/>
      <span><strong>{t.title}</strong><small>Karlskrona Kungsplan · <time dateTime={replay.service}>{dateLabel(replay.service,lang,true)}</time></small></span>
      {change && <b>{first.time}<ArrowRight size={15} aria-hidden/><span className="sr"> {t.to} </span>{change.time}</b>}
      <ChevronDown size={18} aria-hidden/>
    </summary>
    <div className="release-body">
      <div>
        <h2>{t.trip} · <time dateTime={replay.service}>{dateLabel(replay.service,lang,true)}</time></h2>
        <p><strong>05:45 Kallinge torg → {first.arrival} Karlskrona centrum</strong></p>
        {change && <p>{t.change(short(change.day))}</p>}
        <p>{t.decision}</p>
        <p>{t.gap}</p>
        <p>{t.limit}</p>
        <a href={method} target="_blank" rel="noopener noreferrer">{t.method}<ArrowUpRight size={14} aria-hidden/></a>
      </div>
      <div>
        <table>
          <caption><span className="sr">Karlskrona Kungsplan · {dateLabel(replay.service,lang,true)}. </span>{t.downloads}</caption>
          <thead><tr>{t.headings.map(h=><th key={h} scope="col">{h}</th>)}</tr></thead>
          <tbody>{replay.events.map(e=><tr key={e.day} className={e.status==='held'?'release-held':undefined}>
            <th scope="row">
              <a href={fileURL(e.day)} target="_blank" rel="noopener noreferrer">
                <time dateTime={e.day}>{short(e.day)}</time><span className="sr"> ZIP</span>
              </a>
            </th>
            <td><time dateTime={e.version}>{short(e.version)}</time></td>
            <td><strong>{e.status==='held'?t.held:e.time}</strong></td>
            <td><time dateTime={e.baseline}>{short(e.baseline)}</time></td>
          </tr>)}</tbody>
        </table>
      </div>
    </div>
  </details>
}
