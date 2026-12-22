"""GitHub-only production/review state. Never calls a TikTok publishing endpoint."""
from datetime import datetime, timedelta, date
from zoneinfo import ZoneInfo
from pathlib import Path
import base64, hashlib, json, os, re, subprocess, sys
from urllib.parse import quote, urlsplit

REPO='estebansanchezoficial/reto-visual-70'
OWNER='estebansanchezoficial'
PREFIX='rv70-review-'
TERMINAL={'PUBLISHED_OWNER_CONFIRMED','SCHEDULED_USER_REPORTED','SCHEDULED_VERIFIED_TIKTOK','PUBLISHED_VERIFIED_TIKTOK','SUPERSEDED','SCHEDULED_VERIFIED_BUFFER','PUBLISHED_REPORTED_BUFFER','BUFFER_SENT_PENDING_URL'}
ROOT=Path(__file__).resolve().parent.parent
OUT=ROOT/'output/current'
NOW=lambda:datetime.now(ZoneInfo('America/Mexico_City'))

def buffer_active():
    # Require a separate, deliberate opt-in after a successful recovery check.
    return (os.environ.get('RV70_BUFFER_ENABLED') == 'true'
            and os.environ.get('RV70_BUFFER_RECOVERED') == 'true'
            and NOW().timestamp() >= 1798745707)

def gh(*args, payload=None):
    p=subprocess.run(['gh',*args],input=json.dumps(payload) if payload is not None else None,text=True,encoding='utf-8',capture_output=True)
    if p.returncode:raise RuntimeError(f'GitHub operation failed ({args[0]}): {p.stderr[:500]}')
    return p.stdout

def api(path,payload=None):
    args=['api',path]
    if payload is not None:args+=['--method','POST','--input','-']
    return json.loads(gh(*args,payload=payload))

def releases():
    return [r for page in json.loads(gh('api',f'repos/{REPO}/releases?per_page=100','--paginate','--slurp')) for r in page if r['tag_name'].startswith(PREFIX)]

def state(release):
    return json.loads(release['body'])

def issues():
    return json.loads(gh('issue','list','-R',REPO,'--state','all','--limit','500','--json','number,body,state,title'))

def issue_for(tag):
    return next((i for i in issues() if f'<!-- {tag} -->' in i['body']),None)

def review_url(number):
    return f'https://github.com/{REPO}/issues/{number}'

def authenticated_asset_url(url):
    parsed=urlsplit(url)
    assert parsed.scheme=='https' and parsed.netloc=='github.com'
    assert parsed.path.startswith(f'/{REPO}/releases/download/')
    return 'https://github.com/login?return_to='+quote(parsed.path,safe='')

def review_page(release):
    """Stable entry point in notifications; private media is never published."""
    record=state(release)
    episode=4+(date.fromisoformat(record['date'])-date(2026,11,1)).days
    assert episode>=4
    path=f'reviews/video-{episode:03d}.md'
    url=f'https://github.com/{REPO}/blob/main/{path}'
    if record['status']=='SUPERSEDED':return url
    assets={a['name']:a for a in release.get('assets',[])}
    assert 'video.mp4' in assets and record.get('sha256'), 'Do not notify a delivery without verified video'
    lines=[f"# Video {episode:03d} · versión {record.get('revision',1)}",'',f"Estado: **{record['status']}** · Fecha propuesta: **{record['date']}, 19:00 Ciudad de México**.",'',
        f"**[VER O DESCARGAR EL VIDEO CON VOZ]({authenticated_asset_url(assets['video.mp4']['browser_download_url'])})**",'',
        'El video está en una entrega privada de revisión. El botón pasa por GitHub para iniciar sesión antes de descargar. Usa **estebansanchezoficial** en Chrome o Safari; estar conectado en GitHub Mobile no conecta automáticamente ese navegador. Si la app intenta abrir el enlace y falla, usa su opción «Abrir en el navegador». No hace falta publicar el borrador ni crear otra cuenta.', '',
        'Si aparece «404», no cambies permisos ni vuelvas a generar el video: comprueba que ese navegador tiene la cuenta propietaria. El archivo descargado se llama video.mp4; esta página indica su versión y hash para distinguirlo de descargas anteriores.','']
    if record['status']=='PUBLISHED_OWNER_CONFIRMED':
        lines += [f"Publicado el {record['published_at']} · [Ver en TikTok]({record['tiktok_url']})",'']
    for name,label in [('portada.jpg','Descargar portada'),('descripcion.txt','Descargar descripción')]:
        if name in assets:lines += [f"[{label}]({authenticated_asset_url(assets[name]['browser_download_url'])})",'']
    lines += [f"SHA-256 del MP4: `{record['sha256']}`",'', 'Vuelve al aviso de revisión para copiar su orden APROBAR o pedir CORREGIR. La descarga no aprueba, programa ni publica el video.','']
    body='\n'.join(lines)
    current=subprocess.run(['gh','api',f'repos/{REPO}/contents/{path}'],text=True,encoding='utf-8',capture_output=True)
    payload={'message':f'Update private review access for video {episode:03d}','content':base64.b64encode(body.encode()).decode()}
    if current.returncode==0:
        existing=json.loads(current.stdout)
        if base64.b64decode(existing['content']).decode()==body:return url
        payload['sha']=existing['sha']
    elif '404' not in current.stderr:raise RuntimeError('Could not read review access page')
    saved=json.loads(gh('api',f'repos/{REPO}/contents/{path}','--method','PUT','--input','-',payload=payload))
    # Verify the written blob without relying on an immediate read from main.
    content=body.encode()
    expected=hashlib.sha1(f'blob {len(content)}\0'.encode()+content).hexdigest()
    if saved['content']['sha']!=expected:
        raise RuntimeError('Saved review page does not match the requested content')
    return url

def refresh_review_links(number,before,after):
    """Draft URLs may change when notes/state change; keep the review current."""
    issue=json.loads(gh('issue','view',str(number),'-R',REPO,'--json','body'))
    body=issue['body'];old=before['html_url'];new=after['html_url']
    updated=body.replace(old,new).replace(quote(urlsplit(old).path,safe=''),quote(urlsplit(new).path,safe=''))
    old_video=next((a['browser_download_url'] for a in before.get('assets',[]) if a['name']=='video.mp4'),None)
    new_video=next((a['browser_download_url'] for a in after.get('assets',[]) if a['name']=='video.mp4'),None)
    if old_video and new_video:updated=updated.replace(old_video,new_video)
    if '<!-- access-v2 -->' in body:review_page(after)
    if updated!=body:gh('issue','edit',str(number),'-R',REPO,'--body',updated)

def target_date():
    today=NOW().date()
    first_day=date(2026,11,1)
    tomorrow=max(today+timedelta(days=1),first_day)
    requested=os.environ.get('GENERATION_DATE','').strip()
    if not requested:
        if os.environ.get('GITHUB_EVENT_NAME')=='schedule' and NOW().hour<20:
            return max(today,first_day).isoformat()
        return tomorrow.isoformat()
    selected=date.fromisoformat(requested)
    earliest=max(today-timedelta(days=1),first_day)
    assert selected.isoformat()==requested and earliest<=selected<=today+timedelta(days=7), (
        'Manual preparation date must be between yesterday and seven days from today'
    )
    return selected.isoformat()

REVIEW_ASSETS={'video.mp4','portada.jpg','descripcion.txt','verificacion-final.json',
               'plan.json','comparison.json','music.json'}
WAITING={'READY_FOR_REVIEW','APPROVED_PENDING_TIKTOK'}

def can_prepare(current, day, repair_tag=None):
    """Allow an older completed render without inferring a publication."""
    pending_dates=set()
    for release in current:
        record=state(release)
        status=record.get('status')
        previous=record.get('date')
        tag=release.get('tag_name','')
        if repair_tag and tag==repair_tag:
            continue  # caller checks failed status and empty assets
        if previous==day or tag.startswith(PREFIX+day+'-'):
            return False
        if status in TERMINAL:
            continue
        if status not in WAITING or not previous or previous>=day or previous in pending_dates:
            return False
        if not re.fullmatch(PREFIX+re.escape(previous)+r'-v[1-9][0-9]*',tag):
            return False
        if not re.fullmatch(r'[0-9a-f]{64}',record.get('sha256') or ''):
            return False
        if not REVIEW_ASSETS <= {a['name'] for a in release.get('assets',[])}:
            return False
        if status=='APPROVED_PENDING_TIKTOK' and not record.get('approval_comment'):
            return False
        pending_dates.add(previous)
    return True

def gate():
    day=target_date()
    allowed=can_prepare(releases(),day)
    with Path(os.environ['GITHUB_OUTPUT']).open('a') as output:output.write(f'allowed={str(allowed).lower()}\n')
    print('New generation allowed:',allowed)

def content_history():
    history=json.loads((ROOT/'daily/content-history.json').read_text(encoding='utf-8'))
    for release in releases():
        if not any(a['name']=='plan.json' for a in release['assets']):continue
        folder=ROOT/'output/history'/release['tag_name'];folder.mkdir(parents=True,exist_ok=True)
        gh('release','download',release['tag_name'],'-R',REPO,'--pattern','plan.json','--dir',str(folder))
        plan=json.loads((folder/'plan.json').read_text(encoding='utf-8'));record=state(release)
        plan.update(family=plan.get('family','color'),sha256=record.get('sha256'),revision=plan.get('revision',int(release['tag_name'].rsplit('-v',1)[1])),status=record['status'])
        history.append(plan)
    return history

def correct():
    assert api(f'repos/{REPO}')['private'] is False
    tag=os.environ['CORRECTION_TAG']
    assert re.fullmatch(r'rv70-review-\d{4}-\d{2}-\d{2}-v\d+',tag)
    current=releases();old=next(r for r in current if r['tag_name']==tag);record=state(old)
    if record['status']!='CORRECTION_REQUESTED':print('Correction already handled or not requested; no retry.');return
    history=content_history();original=next(h for h in history if h.get('date')==record['date'] and h.get('revision',1)==int(tag.rsplit('-v',1)[1]))
    text=record['correction_text']
    # Supported automatic corrections change puzzle content/mechanic. Never claim
    # to have applied arbitrary animation, layout, audio or licensing instructions.
    unsupported=re.search(r'boca|manos|avatar|volumen|m[uú]sica|voz|arriba|abajo|grande|peque[nñ]|tama[nñ]|posici[oó]n|velocidad|subt[ií]tulo',text,re.I)
    supported=re.search(r'repit|repet|igual|parecid|distint|otro|acertijo|reto|din[aá]mica|contenido|c[aá]lculo|vocal|patr[oó]n|matem[aá]tic|cat[aá]logo|pdf',text,re.I)
    requested_math=bool(re.search(r'matem[aá]tic|preparatoria|cat[aá]logo|pdf',text,re.I))
    # Finite bank supports mathematics. Do not silently substitute color/vowels.
    if re.search(r'vocal|colores|patr[oó]n|l[oó]gica verbal',text,re.I) and not requested_math:unsupported=True
    if unsupported or not supported:
        record.update(status='CORRECTION_NEEDS_MANUAL',correction_block_reason='El cambio solicitado no está implementado en el corrector automático de contenido. Se necesita intervención; no se generó una supuesta corrección.')
        gh('release','edit',tag,'-R',REPO,'--notes',json.dumps(record));notify();return
    revision=int(tag.rsplit('-v',1)[1])+1;newtag=tag.rsplit('-v',1)[0]+f'-v{revision}'
    assert not any(r['tag_name']==newtag for r in current), 'Version already reserved; reconcile before retry'
    record['status']='CORRECTING'
    gh('release','edit',tag,'-R',REPO,'--notes',json.dumps(record))
    replacement={'status':'PREPARING','date':record['date'],'revision':revision,'scheduled':False,'published':False,'parent_tag':tag,'review_issue':record['review_issue'],'correction_text':text,'correction_source':record['correction_source'],'correction_request_id':record['correction_request_id']}
    gh('release','create',newtag,'-R',REPO,'--draft','--target','main','--title',f"Reto Visual 70 — revisión {record['date']} v{revision}",'--notes',json.dumps(replacement))
    replacement['requested_family']='catalog_math'
    deliver(newtag,replacement,history,rejected_family=original.get('family','color'))
    record.update(status='SUPERSEDED',replacement_tag=newtag)
    gh('release','edit',tag,'-R',REPO,'--notes',json.dumps(record))
    notify()

def prepare(repair=False):
    repo=api(f'repos/{REPO}')
    assert repo['private'] is False, 'Stop: free public-runner condition changed'
    current=releases()
    day=target_date();tag=PREFIX+day+'-v1'
    record={'status':'PREPARING','date':day,'scheduled':False,'published':False}
    if repair:
        reserved=next((r for r in current if r['tag_name']==tag),None)
        assert reserved and state(reserved)['status']=='FAILED_NEEDS_REVIEW' and not reserved['assets'], 'Repair requires a reviewed failed reservation with no uploaded assets'
        assert can_prepare(current,day,repair_tag=tag)
        record['manual_repair_run']=os.environ.get('RUN_URL')
        gh('release','edit',tag,'-R',REPO,'--notes',json.dumps(record))
    else:
        if not can_prepare(current,day):
            print('Date reserved or unresolved technical state. No generation or retry.');return
        gh('release','create',tag,'-R',REPO,'--draft','--target','main','--title',f'Reto Visual 70 — revisión {day}','--notes',json.dumps(record))
    deliver(tag,record,content_history())

def deliver(tag,record,history,rejected_family=None):
    OUT.mkdir(parents=True,exist_ok=True)
    history_path=ROOT/'output/content-history.json'
    history_path.write_text(json.dumps(history,ensure_ascii=False),encoding='utf-8')
    try:
        # Reject an exhausted/reused catalog before model downloads or synthesis.
        import catalog
        catalog.select(history,rejected_family,record['date'])
        subprocess.run([sys.executable,str(ROOT/'daily/prepare_models.py')],check=True)
        args=[sys.executable,str(ROOT/'daily/generate.py'),'--date',record['date'],'--revision',str(record.get('revision',1)),'--history',str(history_path)]
        if rejected_family:args+=['--rejected-family',rejected_family]
        if record.get('requested_family'):args+=['--family',record['requested_family']]
        subprocess.run(args,check=True)
        qa=json.loads((OUT/'verificacion-final.json').read_text())
        assert qa['status']=='PASS_PENDING_USER_APPROVAL'
        names=['video.mp4','portada.jpg','descripcion.txt','verificacion-final.json','manifest.json','plan.json','revision.jpg','narracion.json','comparison.json','music.json','verificacion-sin-musica.json']
        gh('release','upload',tag,*[str(OUT/n) for n in names],'-R',REPO)
        # Verify remote bytes, not only upload exit status.
        verify=ROOT/'output/download-check';verify.mkdir(exist_ok=True,parents=True)
        gh('release','download',tag,'-R',REPO,'--pattern','video.mp4','--dir',str(verify))
        assert hashlib.sha256((verify/'video.mp4').read_bytes()).hexdigest()==qa['sha256']
        plan=json.loads((OUT/'plan.json').read_text(encoding='utf-8'))
        record.update(family=plan['family'],revision=plan['revision'],status='READY_FOR_REVIEW',sha256=qa['sha256'],bytes=qa['bytes'],music_embedded=qa.get('music_embedded',False),music=qa.get('music'),run_url=os.environ.get('RUN_URL'))
        if plan.get('catalog_version'):
            record.update(catalog_version=plan['catalog_version'],pack_id=plan['pack_id'],topic_title=plan['topic_title'],catalog_ids=[r['catalog_id'] for r in plan['rounds']])
        if plan.get('catalog_version')==2:
            record['levels']=[r['level'] for r in plan['rounds']]
            record['level_names']=', '.join(r['difficulty'].lower() for r in plan['rounds'])
        record.update(duration_seconds=qa['duration'],procedure_version=plan.get('procedure_version',0))
        gh('release','edit',tag,'-R',REPO,'--notes',json.dumps(record))
        print(json.dumps(record))
    except Exception as error:
        record['status']='FAILED_NEEDS_REVIEW'
        if isinstance(error,ValueError):record['correction_block_reason']=str(error)
        gh('release','edit',tag,'-R',REPO,'--notes',json.dumps(record))
        raise

def notify():
    for release in releases():
        record=state(release);tag=release['tag_name']
        if record['status'] in TERMINAL:continue
        # Keep historical reviews and approval records, without daily reminder storms.
        if record['status'] in WAITING and record['date']<NOW().date().isoformat() and record.get('date')!=os.environ.get('GENERATION_DATE') and not os.environ.get('CORRECTION_TAG'):
            continue
        existing=issue_for(tag) or next((i for i in issues() if i['number']==record.get('review_issue')),None)
        auto_enabled=buffer_active() and record.get('music_embedded')
        refresh=existing and record['status']=='READY_FOR_REVIEW' and (record['sha256'] not in existing['body'] or '<!-- access-v2 -->' not in existing['body'] or (auto_enabled and '<!-- buffer-auto-v1 -->' not in existing['body']))
        marker=f'<!-- notice-{NOW().date().isoformat()} -->'
        if existing and record['status'] in ['FAILED_NEEDS_REVIEW','CORRECTION_NEEDS_MANUAL']:
            attention=f"<!-- attention-{tag}-{record['status']} -->"
            comments=api(f"repos/{REPO}/issues/{existing['number']}/comments?per_page=100")
            if not any(attention in c['body'] for c in comments):
                api(f"repos/{REPO}/issues/{existing['number']}/comments",{'body':f"{attention}\nNo se pudo completar la corrección: {record.get('correction_block_reason','falló la ejecución técnica; revisar Actions')}. Se conserva la versión anterior y se bloquea cualquier aprobación/programación. No habrá reintento automático. Ejecución: {os.environ.get('RUN_URL','')}"})
            continue
        if existing and not refresh:
            if record['status']!='READY_FOR_REVIEW' or record['date']!=NOW().date().isoformat():continue
            comments=api(f"repos/{REPO}/issues/{existing['number']}/comments?per_page=100")
            if marker in existing['body'] or any(marker in c['body'] for c in comments):continue
            api(f"repos/{REPO}/issues/{existing['number']}/comments",{'body':f"{marker}\n@{OWNER} · [Revisar el video de hoy]({review_url(existing['number'])}). Si apruebas esta versión, comenta `APROBAR {record['sha256']}`. La publicación sigue siendo manual."})
            continue
        url=review_page(release) if record['status']=='READY_FOR_REVIEW' else release['html_url']
        if record['status']=='READY_FOR_REVIEW':
            sha=record['sha256']
            music_notice=('El MP4 ya incluye Cipher — Kevin MacLeod, CC BY 4.0, con crédito en la descripción. Revisa voz y música juntas; no añadas otra pista en TikTok. La mezcla usa -24 dB durante la voz y -20 dB en las pausas, con transiciones suaves.' if record.get('music_embedded') else 'La música nativa se añade en TikTok: Inside Algorithm — Cool Ember Sync, suave (-24 dB), entrada 1 s y salida 2 s. La disponibilidad de la canción debe comprobarse allí.')
            automatic_notice=('Después de APROBAR se inicia la programación automática en Buffer para la fecha propuesta a las 19:00 Ciudad de México. Recibirás confirmación con ID y fecha tras comprobarla. Si queda menos de 15 minutos, el proceso se detiene para acordar otra fecha. Solo después de aprobar se crea una copia pública del MP4 aprobado para que Buffer pueda leerlo; el borrador de revisión permanece privado.' if buffer_active() and record.get('music_embedded') else 'Publicación manual en TikTok Studio. Antes de cargar, revisa publicaciones, borradores y cola.')
            auto_marker='<!-- buffer-auto-v1 -->' if auto_enabled else ''
            body=f'''<!-- {tag} -->
{marker}
<!-- access-v2 -->
{auto_marker}
**Versión vigente: v{record.get('revision',1)} · Dinámica: {record.get('topic_title') or {'arithmetic':'cálculos','vowels':'vocales en palabras','pattern':'secuencias de figuras','color':'memoria de colores'}.get(record.get('family','color'),record.get('family'))}**

{('Catálogo original en español · niveles '+record.get('level_names','básico, intermedio y avanzado')+' · respuesta y explicación al final de cada nivel · ejercicios: '+', '.join(record['catalog_ids'])) if record.get('catalog_version') else ''}

**[ABRIR LA PÁGINA FIJA DEL VIDEO Y DESCARGAR]({url})**

El enlace de esta notificación siempre abre la página del episodio, con la versión vigente y botones para video, portada y descripción. La descarga del MP4 pasa por el inicio de sesión de GitHub para evitar abrir directamente un borrador sin acceso. Usa **estebansanchezoficial en Chrome o Safari**. Desde GitHub Mobile, elige «Abrir en el navegador» si el enlace no se abre correctamente. No hay que buscar entre lanzamientos.

Fecha propuesta: **{record['date']} a las 19:00, Ciudad de México**.

{record.get('duration_seconds',70)} s · 1080 × 1920 · 30 FPS · avatar abrazando el acertijo · prueba técnica y descarga verificadas.

{('Incluye «Este es el procedimiento» después de cada respuesta: tres pasos de cuatro segundos por nivel, con operaciones para llegar al resultado.') if record.get('procedure_version') else ''}

Para aprobar este archivo exacto, comenta esta línea (puedes copiarla desde el teléfono):

`APROBAR {sha}`

Para pedir cambios, copia y completa:

`CORREGIR: [qué debe cambiar]. Corrígelo y vuelve a notificarme hoy para revisión; no lo programes sin mi aprobación.`

La orden inicia una corrección en la nube en cuanto se recibe, sin esperar al aviso de las 09:00. La nueva versión pasa comparación con videos anteriores, render y verificación antes de avisarte en este mismo hilo. La aprobación anterior queda anulada. Si la ejecución falla o el cambio necesita intervención, recibirás el aviso de bloqueo ese mismo día; no se marcará como corregido sin evidencia.

El corrector selecciona ejercicios matemáticos nuevos del catálogo, con tres niveles y soluciones. Compara también las versiones rechazadas; si no hay una selección válida, bloquea la entrega. Otros temas, cambios de voz, avatar, animación o encuadre requieren intervención y generan un aviso.

La aprobación registra tu decisión; **no significa que esté programado en TikTok**. {music_notice} Mantener activado «Creado por IA». {automatic_notice}

Tras comprobar que el video es público, registra su URL y hora real de CDMX (sustituye ID y fecha):

`CONFIRMAR_PUBLICO {sha} https://www.tiktok.com/@retovisual70/video/ID AAAA-MM-DDTHH:MM:SS-06:00`

La siguiente fecha se prepara de forma independiente. No repitas la carga si ya existe. Nunca se envía un archivo sin la aprobación de su hash exacto.

SHA-256: `{sha}`
Ejecución: {record.get('run_url','')}
'''
            title=f"Revisar video v{record.get('revision',1)} — {record['date']} · Reto Visual 70"
        else:
            title=f"Atención: preparación {record['date']} · Reto Visual 70"
            body=f"<!-- {tag} -->\nEstado: {record['status']}. No se generará otro video ni se reintentará automáticamente. Revisa [Actions](https://github.com/{REPO}/actions) antes de intervenir."
        if refresh:
            gh('issue','edit',str(existing['number']),'-R',REPO,'--title',title,'--body',body)
            change=('Programación automática tras APROBAR configurada; el archivo sigue siendo el mismo y aún necesita tu aprobación.' if auto_enabled and '<!-- buffer-auto-v1 -->' not in existing['body'] else 'Acceso de descarga actualizado; el archivo sigue siendo el mismo.') if record['sha256'] in existing['body'] else 'Nueva versión corregida y verificada.'
            api(f"repos/{REPO}/issues/{existing['number']}/comments",{'body':f"{change} [Abre la página fija del video]({url}). El mensaje principal incluye la orden de aprobación con el hash exacto. No está programado ni publicado."})
            print('Review notification updated:',existing['number'])
        else:
            result=api(f'repos/{REPO}/issues',{'title':title,'body':body,'assignees':[OWNER]})
            print('Review notification:',result['html_url'])

def morning_check():
    """Check persisted production QA before review; never generate or approve."""
    day=NOW().date().isoformat()
    packages=releases()
    current=[r for r in packages if state(r)['date']==day and state(r)['status']!='SUPERSEDED']
    assert len(current)==1, 'Morning check: missing or ambiguous delivery for '+day
    release=current[0];record=state(release)
    allowed={'READY_FOR_REVIEW','APPROVED_PENDING_TIKTOK'} | TERMINAL
    assert record['status'] in allowed, 'Morning check: delivery blocked in '+record['status']
    assert re.fullmatch(r'[0-9a-f]{64}',record.get('sha256','')), 'Morning check: missing verified hash'
    if record.get('procedure_version')==2:
        import league
        levels=tuple(record['levels'])
        assert levels in [week[2] for week in league.WEEK]
        assert record['duration_seconds']==league.duration(levels)
    else:
        assert record.get('duration_seconds')==106 and record.get('procedure_version')==1, 'Morning check: unexpected video format'
    assert record.get('music_embedded') is True, 'Morning check: embedded music unverified'
    required=REVIEW_ASSETS
    assert required <= {a['name'] for a in release.get('assets',[])}, 'Morning check: incomplete production assets'
    print('Morning delivery verified:',day,record['status'],record['sha256'])

def failure_notice():
    # Also covers dependency/download failures before a release reservation exists.
    notify()
    if any(state(r)['status']=='FAILED_NEEDS_REVIEW' for r in releases()):return
    marker=f'<!-- rv70-cloud-failure-{NOW().date().isoformat()} -->'
    if any(marker in i['body'] for i in issues()):return
    url=os.environ.get('RUN_URL',f'https://github.com/{REPO}/actions')
    api(f'repos/{REPO}/issues',{'title':'Atención: fallo de producción en nube · Reto Visual 70','body':f'{marker}\nLa ejecución no terminó correctamente. [Revisar el fallo]({url}). No se programó un video. Los respaldos verifican la reserva de la fecha y los bloqueos técnicos. Una reserva fallida requiere reconciliación antes de intervenir.','assignees':[OWNER]})

def remind():
    if NOW().hour>=19:return
    for release in releases():
        record=state(release)
        if record['status']!='APPROVED_PENDING_TIKTOK' or record['date']!=NOW().date().isoformat():continue
        issue=issue_for(release['tag_name'])
        if not issue:continue
        marker=f"<!-- publish-reminder-{record['date']} -->"
        comments=api(f"repos/{REPO}/issues/{issue['number']}/comments?per_page=100")
        if any(marker in c['body'] or
               (c.get('user',{}).get('login')==OWNER and 'Programación verificada' in c['body']
                and 'TikTok Studio' in c['body'] and record['date'] in c['body'])
               for c in comments):continue
        music_step=('La música autorizada ya está integrada; conserva su crédito y el aviso de IA.' if record.get('music_embedded') else 'Añade la música nativa y activa el aviso de IA.')
        connection_step=('La automatización está habilitada, pero falta confirmar el resultado de esta entrega. Revisa Actions y Buffer; no hagas otra carga.' if buffer_active() and record.get('music_embedded') else 'Publicación manual. Comprueba la visibilidad pública antes de registrar el enlace y la hora.')
        api(f"repos/{REPO}/issues/{issue['number']}/comments",{'body':f"{marker}\nAviso previo a las 19:00: este archivo está aprobado, y aún no consta una confirmación de publicación. {music_step} [Abrir revisión vigente]({review_url(issue['number'])}). Verifica primero que no esté ya programado; no duplicar la carga. {connection_step}"})

def comment():
    event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
    if event['sender']['login']!=OWNER or event['comment']['user']['login']!=OWNER:return
    if event['issue'].get('pull_request'):return
    match=re.search(r'<!-- (rv70-review-\d{4}-\d{2}-\d{2}-v\d+) -->',event['issue']['body'] or '')
    if not match:return
    tag=match.group(1);release=next(r for r in releases() if r['tag_name']==tag);record=state(release)
    text=event['comment']['body'].strip();sha=record.get('sha256')
    if record.get('review_issue',event['issue']['number']) != event['issue']['number']:
        return
    if text==f'APROBAR {sha}' and sha and record['status']=='READY_FOR_REVIEW':
        folder=ROOT/'output/approval-check';folder.mkdir(parents=True,exist_ok=True)
        gh('release','download',tag,'-R',REPO,'--pattern','video.mp4','--dir',str(folder))
        assert hashlib.sha256((folder/'video.mp4').read_bytes()).hexdigest()==sha
        record.update(status='APPROVED_PENDING_TIKTOK',approval_comment=event['comment']['html_url'])
        enabled=buffer_active() and record.get('music_embedded')
        message=('Aprobación registrada para este SHA-256. Iniciaré la programación en Buffer con música integrada, crédito y aviso IA, para las 19:00 Ciudad de México. Recibirás confirmación con ID y fecha solo después de comprobarla; esta recepción todavía no confirma programación.' if enabled else ('Aprobación registrada para este SHA-256. El MP4 ya incluye la música autorizada. **Publicación manual en TikTok Studio**; conservar aviso de IA y crédito musical. Esta acción todavía no publica ni programa el video.' if record.get('music_embedded') else 'Aprobación registrada para este SHA-256. **Pendiente programar realmente en TikTok** con aviso de IA y música nativa. Esta acción no publica ni programa el video.'))
    elif text.startswith('CORREGIR:') and record['status'] in ['READY_FOR_REVIEW','APPROVED_PENDING_TIKTOK','CORRECTION_NEEDS_MANUAL']:
        record.update(status='CORRECTION_REQUESTED',correction_text=text,correction_request_id=event['comment']['id'],correction_source=event['comment']['html_url'],review_issue=event['issue']['number'])
        record.pop('approval_comment',None)
        message='Corrección recibida. Prepararé una nueva versión en la nube y volveré a notificarte en este mismo hilo al terminar, sin esperar a mañana. No se programa sin tu nueva aprobación; si falla o requiere intervención, se avisará el bloqueo.'
    elif sha and record['status']=='APPROVED_PENDING_TIKTOK' and record.get('approval_comment'):
        if not re.fullmatch('[a-f0-9]{64}',sha) or not any(i['number']==event['issue']['number'] and f'<!-- {tag} -->' in i['body'] for i in issues()):
            return
        if text == f'VERIFICAR_ARCHIVO {sha}':
            from tempfile import TemporaryDirectory
            with TemporaryDirectory() as tmp:
                gh('release','download',tag,'-R',REPO,'--pattern','video.mp4','--dir',tmp)
                data=(Path(tmp)/'video.mp4').read_bytes()
                if hashlib.sha256(data).hexdigest()!=sha or len(data)!=record['bytes']:
                    raise ValueError('Approved MP4 mismatch')
                print('Verified private MP4',tag,len(data),sha)
            return
        if not re.fullmatch(rf'CONFIRMAR_PUBLICO {sha} https://www\.tiktok\.com/@retovisual70/video/[1-9][0-9]{{17,19}} [0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}}T[0-9]{{2}}:[0-9]{{2}}:[0-9]{{2}}-06:00',text):
            return
        url,stamp=text.split()[-2:]
        instant=datetime.fromisoformat(stamp)
        if instant>NOW() or instant.date()<date.fromisoformat(record['date'])-timedelta(days=1):
            raise ValueError('Invalid publication time')
        if any((state(r).get('tiktok_url') or '').split('?')[0].rstrip('/')==url for r in releases()):
            raise ValueError('Duplicate TikTok URL')
        record.update(status='PUBLISHED_OWNER_CONFIRMED',tiktok_url=url,published_at=stamp,
                      publication_comment=event['comment']['html_url'],published=True,scheduled=False)
        message=f'Publicación pública confirmada por el propietario en TikTok Studio · {stamp} · {url} · SHA-256 {sha}.'
    else:return
    gh('release','edit',tag,'-R',REPO,'--notes',json.dumps(record))
    refreshed=api(f"repos/{REPO}/releases/{release['id']}")
    refresh_review_links(event['issue']['number'],release,refreshed)
    api(f"repos/{REPO}/issues/{event['issue']['number']}/comments",{'body':message})
    if record['status']=='APPROVED_PENDING_TIKTOK' and buffer_active() and record.get('music_embedded'):
        try:gh('workflow','run','buffer-programar.yml','-R',REPO,'--ref','main','-f',f'review_tag={tag}')
        except Exception:
            api(f"repos/{REPO}/issues/{event['issue']['number']}/comments",{'body':'No se pudo iniciar la programación automática. La aprobación se conserva, pero no se confirmó una programación. Revisar Actions y Buffer antes de intervenir; no repetir la carga.'})
            raise
    if record['status']=='CORRECTION_REQUESTED':
        try:gh('workflow','run','produccion-diaria.yml','-R',REPO,'--ref','main','-f','mode=correct','-f',f'correction_tag={tag}')
        except Exception:
            record.update(status='CORRECTION_NEEDS_MANUAL',correction_block_reason='No se pudo iniciar la ejecución de corrección. Revisar permisos/Actions; no se ha corregido el archivo.')
            gh('release','edit',tag,'-R',REPO,'--notes',json.dumps(record));notify();raise
    if record['status']=='PUBLISHED_OWNER_CONFIRMED':
        gh('issue','close',str(event['issue']['number']),'-R',REPO)

if __name__=='__main__':
    assert os.environ.get('GITHUB_REPOSITORY',REPO)==REPO
    {'prepare':prepare,'gate':gate,'morning-check':morning_check,'correct':correct,'repair':lambda:prepare(repair=True),'notify':notify,'comment':comment,'failure':failure_notice,'remind':remind}[sys.argv[1]]()
