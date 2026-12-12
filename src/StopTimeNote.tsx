import type { Language } from './schedule.ts'
import type { StopTime } from './stopTime.ts'
import './stopTime.css'

export function StopTimeNote({finding,at,lang}:{finding:StopTime,at:string,lang:Language}) {
  const en=lang==='en'
  const listed=finding.status==='listed'
  return <section className="stop-time-note" data-stop-time={finding.status}>
    <strong>{en?'Boarding stop only':'Endast påstigningshållplatsen'}</strong>
    <p>{en ? (listed
      ? 'This line still lists a departure at '+at+' here. Its destination is unconfirmed.'
      : 'The later file lists no regular departure here at '+at+' on this line.')
      : (listed
        ? 'Linjen har fortfarande en avgång här kl. '+at+'. Resmålet är inte bekräftat.'
        : 'I den senare filen finns ingen ordinarie avgång här kl. '+at+' på denna linje.')}</p>
    {!!finding.terminal.length && <p>{en
      ? 'A bus arrives here at that minute and ends its trip. This is not a departure.'
      : 'En buss anländer hit samma minut och avslutar sin tur. Det är ingen avgång.'}</p>}
    <small>{en?'All directions checked. The full journey still needs review.'
      :'Alla riktningar har kontrollerats. Hela resan behöver fortfarande granskas.'}</small>
  </section>
}
