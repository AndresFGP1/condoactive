"""Prueba de extremo a extremo (navegador real + servidor + base de datos temporal).
Requiere: pip install -r requirements-dev.txt && playwright install chromium
Uso:      python tools/e2e.py
"""
import os, subprocess, sys, time, tempfile, json, sqlite3, urllib.request
from datetime import date, timedelta
from playwright.sync_api import sync_playwright
REPO=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); PORT=5055; BASE=f'http://127.0.0.1:{PORT}'
SH=os.path.join(REPO,'tools','capturas'); os.makedirs(SH,exist_ok=True)
tmp=tempfile.mkdtemp(); DB=os.path.join(tmp,'e2e.db')
env=dict(os.environ,CONDOACTIVE_DB=DB,PORT=str(PORT),CONDOACTIVE_HASH='pbkdf2:sha256:1000',CONDOACTIVE_SECRET='e2e')
srv=subprocess.Popen([sys.executable,'run.py'],cwd=REPO,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
for _ in range(50):
    try: urllib.request.urlopen(BASE+'/api/salud'); break
    except Exception: time.sleep(0.2)
problemas=[]; log=[]
def ok(c,msg):
    log.append(('OK ' if c else 'FALLA ')+msg)
    if not c: problemas.append(msg)
MANANA=(date.today()+timedelta(days=1)).isoformat()
try:
  with sync_playwright() as p:
    b=p.chromium.launch()
    def contexto(mobile):
        ctx=b.new_context(viewport={'width':390,'height':844} if mobile else {'width':1440,'height':900},is_mobile=mobile,has_touch=mobile)
        pg=ctx.new_page(); errs=[]
        pg.on('console',lambda m: errs.append('consola: '+m.text) if m.type=='error' and not m.text.startswith('Failed to load resource') else None)
        pg.on('pageerror',lambda e: errs.append('js: '+str(e)))
        pg.on('response',lambda r: errs.append(f'http {r.status} {r.url}') if r.status>=400 and r.url.startswith(BASE) and not getattr(pg,'_esperado',False) else None)
        return ctx,pg,errs
    def login(pg,rol,clave):
        pg.goto(BASE+'/index.html'); pg.fill('#correo',rol); pg.fill('#password',clave); pg.click('#btn-login')
    def demo(pg,pref):
        if not pg.locator('details[open]').count(): pg.click('summary')
        pg.click(f'[data-demo^="{pref}@"]')
    for mobile in (False,True):
        tag='mov' if mobile else 'esc'
        ctx,pg,errs=contexto(mobile)
        # --- guardia de sesión
        pg._esperado=True; pg.goto(BASE+'/residente-catalogo.html'); pg.wait_for_url('**/index.html*'); pg._esperado=False
        ok('index.html' in pg.url,f'[{tag}] sin sesión redirige al ingreso')
        # --- login con error
        pg._esperado=True
        login(pg,'residente@condominio.co','incorrecta'); pg.wait_for_selector('#login-msg:not([hidden])')
        ok('incorrectos' in pg.inner_text('#login-msg'),f'[{tag}] mensaje de credenciales incorrectas')
        pg._esperado=False
        pg.screenshot(path=f'{SH}/{tag}_login_error.png')
        # --- login residente
        demo(pg,'residente'); pg.click('#btn-login'); pg.wait_for_url('**/residente-catalogo.html')
        pg.wait_for_selector('.amenity'); n=pg.locator('.amenity').count()
        ok(n==3,f'[{tag}] catálogo muestra {n} amenidades desde el API')
        pg.wait_for_selector('#proximas table'); pg.screenshot(path=f'{SH}/{tag}_catalogo.png',full_page=not mobile)
        # --- reservar tenis para mañana
        pg.locator('.amenity',has_text='Cancha de Tenis 1').get_by_role('link',name='Reservar turno').click()
        pg.wait_for_selector('#horarios .chip'); pg.fill('#fecha',MANANA); pg.dispatch_event('#fecha','change')
        pg.locator('#horarios input:not([disabled])').nth(3).wait_for(state='attached')
        pg.fill('#personas','2'); pg.locator('#horarios .chip',has_text='19:00').click()
        ok(pg.is_enabled('#btn-reservar'),f'[{tag}] botón de reservar se habilita al elegir horario')
        pg.screenshot(path=f'{SH}/{tag}_reservar.png',full_page=not mobile)
        pg.click('#btn-reservar'); pg.wait_for_selector('#dlg-ok[open]')
        codigo=pg.locator('#ok-detalle dd').last.inner_text()
        ok(codigo.startswith('CAN-'),f'[{tag}] reserva creada con código {codigo}')
        pg.screenshot(path=f'{SH}/{tag}_reserva_ok.png')
        pg.click('#ok-pase'); pg.wait_for_selector('.qr-svg')
        ok(codigo in pg.inner_text('#pase'),f'[{tag}] pase muestra el código')
        pg.screenshot(path=f'{SH}/{tag}_pase.png',full_page=not mobile)
        # --- mis reservas y cancelación
        pg.goto(BASE+'/residente-reservas.html'); pg.wait_for_selector('#reservas table')
        filas=pg.locator('#reservas tbody tr').count(); ok(filas>=3,f'[{tag}] mis reservas lista {filas}')
        pg.screenshot(path=f'{SH}/{tag}_reservas.png',full_page=not mobile)
        pg.locator('#reservas tbody tr',has_text='19:00 – 20:00').get_by_role('button',name='Cancelar').click()
        pg.get_by_role('button',name='Sí, cancelar reserva').click(); pg.wait_for_selector('.toast')
        pg.wait_for_selector('#reservas tbody tr')
        ok(pg.locator('#reservas tbody tr',has_text='Cancelada').count()>=1,f'[{tag}] reserva cancelada aparece como cancelada')
        # --- clase y pago
        pg.goto(BASE+'/residente-clases-pagos.html'); pg.wait_for_selector('.option-card')
        pg.locator('.option-card',has_text='Natación Infantil' if mobile else 'Tenis Nivel Básico').click()
        pg.fill('#documento','1.020.456.789'); pg.screenshot(path=f'{SH}/{tag}_pagos.png',full_page=not mobile)
        pg.click('#btn-pagar'); pg.wait_for_selector('#dlg-ok[open]')
        ref=pg.locator('#ok-detalle dd').nth(2).inner_text(); ok(ref.startswith('PSE-'),f'[{tag}] pago aprobado {ref}')
        pg.keyboard.press('Escape'); pg.wait_for_selector('#pagos table')
        ok(pg.locator('#pagos tbody tr').count()==(2 if mobile else 1),f'[{tag}] historial de pagos actualizado')
        pg.locator('.logout, [data-cerrar-sesion]').first.click() if not mobile else pg.click('.mobilebar [data-cerrar-sesion]')
        pg.wait_for_url('**/index.html'); 
        # --- instructor
        demo(pg,'instructor'); pg.click('#btn-login'); pg.wait_for_url('**/instructor-clases.html')
        pg.wait_for_selector('#clases table'); ok(pg.locator('#clases tbody tr').count()==(3 if mobile else 2),f'[{tag}] instructor ve sus clases desde el API')
        pg.screenshot(path=f'{SH}/{tag}_instr_clases.png',full_page=not mobile)
        pg.goto(BASE+'/instructor-nueva-clase.html'); pg.wait_for_selector('#amenidad_id option',state='attached')
        pg.fill('#disciplina',f'Aquagym {tag}'); pg.fill('#fecha',MANANA); pg.fill('#hora_inicio','08:00'); pg.fill('#cupo_max','3')
        pg.screenshot(path=f'{SH}/{tag}_instr_nueva.png',full_page=not mobile)
        pg.click('#btn-guardar'); pg.wait_for_selector('#dlg-ok[open]'); pg.click('#dlg-ok a.btn-primary'); pg.wait_for_selector('#clases table')
        ok(pg.locator('#clases tbody tr',has_text=f'Aquagym {tag}').count()==1,f'[{tag}] clase creada y listada')
        # validación del servidor visible en el formulario
        pg.locator('#clases tbody tr',has_text=f'Aquagym {tag}').get_by_role('link',name='Gestionar').click(); pg.locator('h1',has_text='Editar clase').wait_for()
        pg._esperado=True; pg.fill('#cupo_max','999'); pg.click('#btn-guardar'); pg.wait_for_selector('#form-error:not([hidden])'); pg._esperado=False
        ok(pg.locator('.error-text').count()>=1,f'[{tag}] error de validación del API se muestra junto al campo')
        pg.screenshot(path=f'{SH}/{tag}_instr_error.png')
        # control de acceso: valida un código real
        pg.goto(BASE+'/instructor-acceso.html'); pg.wait_for_selector('#historial')
        pg.fill('#codigo',codigo); pg.click('#btn-validar'); pg.wait_for_selector('.banner-result')
        ok('Pase no vigente' in pg.inner_text('#resultado') or 'cancelado' in pg.inner_text('#resultado').lower() or 'Reserva cancelada' in pg.inner_text('#resultado'),f'[{tag}] validación de código cancelado/no vigente')
        pg.fill('#codigo','ZZZ-000000'); pg.click('#btn-validar'); pg.locator('.banner-result',has_text='no válido').wait_for()
        pg.screenshot(path=f'{SH}/{tag}_acceso.png',full_page=not mobile)
        pg.goto(BASE+'/residente-catalogo.html'); pg.wait_for_url('**/instructor-clases.html')
        ok(True,f'[{tag}] el instructor no puede abrir vistas de residente (redirige)')
        pg.click('.mobilebar [data-cerrar-sesion]') if mobile else pg.click('.sidebar [data-cerrar-sesion]'); pg.wait_for_url('**/index.html')
        # --- administrador
        demo(pg,'admin'); pg.click('#btn-login'); pg.wait_for_url('**/admin-panel.html')
        pg.wait_for_selector('.metric'); pg.wait_for_selector('#reservas table')
        ok(pg.locator('.metric').count()==4,f'[{tag}] panel muestra 4 indicadores')
        pg.screenshot(path=f'{SH}/{tag}_admin_panel.png',full_page=not mobile)
        pg.goto(BASE+'/admin-amenidades.html'); pg.wait_for_selector('#amenidades table'); pg.click('#btn-nueva')
        pg.fill('#nombre',f'Salón Social {tag}'); pg.fill('#aforo_max','40'); pg.fill('#hora_apertura','08:00'); pg.fill('#hora_cierre','20:00')
        pg.screenshot(path=f'{SH}/{tag}_admin_form.png')
        pg.click('#form-amenidad #btn-guardar'); pg.locator('#amenidades tbody tr',has_text=f'Salón Social {tag}').wait_for()
        pg.locator('#amenidades tbody tr',has_text=f'Salón Social {tag}').get_by_role('button',name='Editar').click(); pg.fill('#aforo_max','55')
        pg.click('#form-amenidad #btn-guardar'); pg.locator('#amenidades tbody tr',has_text='55 personas').wait_for()
        ok(True,f'[{tag}] amenidad creada y editada (CRUD)')
        pg._esperado=True; pg.locator('#amenidades tbody tr',has_text='Cancha de Tenis 1').get_by_role('button',name='Eliminar').click(); pg.get_by_role('button',name='Sí, eliminar').click()
        pg._esperado=True; pg.locator('#avisos .toast',has_text='reservas o clases').wait_for(); pg._esperado=False; ok(True,f'[{tag}] no deja eliminar amenidad con reservas (409 explicado)')
        pg.locator('#amenidades tbody tr',has_text=f'Salón Social {tag}').get_by_role('button',name='Eliminar').click(); pg.get_by_role('button',name='Sí, eliminar').click()
        pg.locator('#amenidades tbody tr',has_text=f'Salón Social {tag}').wait_for(state='detached'); ok(True,f'[{tag}] amenidad eliminada')
        pg.goto(BASE+'/admin-usuarios.html'); pg.wait_for_selector('#usuarios table'); pg.click('#btn-invitar')
        pg.fill('#nombre',f'Pedro Díaz {tag}'); pg.fill('#correo',f'pedro.{tag}@condominio.co'); pg.fill('#unidad','Apto 101')
        pg.click('#form-usuario #btn-guardar'); pg.wait_for_selector('#dlg-clave[open]'); clave=pg.inner_text('#clave-temporal'); ok(len(clave)>=8,f'[{tag}] usuario invitado con contraseña temporal')
        pg.screenshot(path=f'{SH}/{tag}_admin_clave.png'); pg.click('#dlg-clave [data-cerrar]')
        pg.select_option('#filtro-rol','residente'); pg.locator('#usuarios tbody tr',has_text=f'Pedro Díaz {tag}').wait_for()
        pg.screenshot(path=f'{SH}/{tag}_admin_usuarios.png',full_page=not mobile)
        pg.locator('#usuarios tbody tr',has_text=f'Pedro Díaz {tag}').get_by_role('button',name='Eliminar').click(); pg.get_by_role('button',name='Sí, eliminar').click()
        pg.locator('#usuarios tbody tr',has_text=f'Pedro Díaz {tag}').wait_for(state='detached'); ok(True,f'[{tag}] usuario eliminado')
        # persistencia en la base de datos
        con=sqlite3.connect(DB); n=con.execute("select count(*) from reservas").fetchone()[0]; con.close()
        ok(n>=5,f'[{tag}] los datos persisten en SQLite (reservas={n})')
        ok(not errs,f'[{tag}] sin errores de consola ni respuestas inesperadas '+('' if not errs else str(errs[:5])))
        ctx.close()
    b.close()
finally:
    srv.terminate()
print('\n'.join(log)); print('\nPROBLEMAS:',problemas if problemas else 'ninguno')
