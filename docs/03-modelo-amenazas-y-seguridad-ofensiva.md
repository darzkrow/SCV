# 🛡️ Modelo de Amenazas y Seguridad Ofensiva (Security by Design)
## Sistema de Control y Gestión de Visitantes (SCGV)
**Filosofía:** "Asumir la brecha" (Assume Breach) y "Pensar como un Hacker"  
**Marcos de Referencia:** STRIDE · OWASP Top 10 (2021) · OWASP API Security Top 10 (2023) · MITRE ATT&CK  
**Clasificación:** Crítico / Confidencial de Seguridad  

---

## 1. Filosofía de Seguridad Ofensiva y Perfiles de Atacantes

Para blindar el SCGV desde su concepción, no basta con aplicar listas de verificación pasivas. Debemos analizar el sistema desde la perspectiva de adversarios reales con diferentes motivaciones, vectores de acceso y capacidades técnicas.

```mermaid
flowchart TD
    subgraph Adversarios["Perfiles de Amenaza"]
        ExtAtk["Atacante Externo\n(Internet / Ciberdelincuente)"]
        MalVisitor["Visitante Malicioso\n(Espionaje / Fraude / Evasión)"]
        InsRecepcion["Operador / Recepción Desleal\n(Fuga de Datos / Acceso Ilegítimo)"]
        TenantSpy["Operador de Otra Sede\n(Espionaje Corporativo Interno)"]
        AdminRogue["Administrador Deshonesto\n(Sabotaje / Borrado de Evidencia)"]
    end

    subgraph Vectores["Vectores de Ataque Primarios"]
        V1["BOLA / IDOR & Bypass Multi-Sede"]
        V2["Race Conditions en Carnets"]
        V3["Exploit de Carga de Imágenes & RCE"]
        V4["Fraude / DoS vía WhatsApp Business"]
        V5["Fuga de Token & Secuestro de Sesión"]
        V6["Manipulación & Borrado de Auditoría"]
    end

    ExtAtk --> V1
    ExtAtk --> V4
    ExtAtk --> V5
    MalVisitor --> V2
    MalVisitor --> V3
    MalVisitor --> V4
    InsRecepcion --> V1
    InsRecepcion --> V6
    TenantSpy --> V1
    AdminRogue --> V6
```

---

## 2. Matriz de Vectores de Ataque: "Cómo lo Rompería un Hacker" vs. Contramedidas

---

### Vector 1: Salto de Tenant / BOLA (Broken Object Level Authorization)
* **Objetivo del Atacante:** Un operador de la Sede "Central" busca espiar visitantes VIP o directivos que ingresan a la Sede "Mariperez", o un atacante en internet intenta listar visitantes manipulando identificadores.

#### 🎯 Cómo lo atacaría un hacker:
1. **Manipulación de Cabecera `X-Sede-Id`:** El atacante inicia sesión legítimamente en Sede Central, intercepta el tráfico con Burp Suite y reemplaza `X-Sede-Id: <UUID_CENTRAL>` por `X-Sede-Id: <UUID_MARIPEREZ>`. Si el backend confía ciegamente en la cabecera, obtendría acceso a datos ajenos.
2. **Inyección de IDOR en la URL:** El atacante envía `GET /api/sedes/UUID_CENTRAL/visitas/UUID_VISITA_MARIPEREZ/` combinando una sede permitida con un ID de visita perteneciente a otra sede.
3. **Contaminación de Pool de Conexiones (Connection Pool Poisoning):** Si el backend usa un pooler (ej. PgBouncer) en modo transacción y ejecuta `SET app.current_sede_id = '...'` sin limpiar la variable al terminar, la siguiente transacción de otro usuario reutilizaría el contexto de sede anterior.

#### 🛡️ Contramedidas Arquitectónicas y de Código:
* **Validación Criptográfica y Relacional en Middleware:**
  ```python
  # core/middleware.py
  class SedeEnforcementMiddleware:
      def __call__(self, request):
          sede_header = request.headers.get('X-Sede-Id')
          if request.user.is_authenticated and sede_header:
              # Verificar si el usuario realmente pertenece a la sede solicitada
              if not request.user.sedes.filter(id=sede_header, activa=True).exists():
                  if request.user.rol_global != 'super_admin':
                      logger.warning(f"SECURITY ALERT: Intento de violación de tenant por {request.user.username}")
                      return JsonResponse({"error": {"code": "FORBIDDEN_SEDE", "message": "Acceso denegado a la sede"}}, status=403)
  ```
* **PostgreSQL RLS Transaccional Estricto (`SET LOCAL`):**
  Se prohíbe el uso de `SET SESSION`. Se utiliza exclusivamente `SET LOCAL` dentro de bloques transaccionales. Al cerrarse la transacción (`COMMIT` o `ROLLBACK`), PostgreSQL destruye automáticamente el contexto, eliminando el riesgo de contaminación de conexiones:
  ```python
  from django.db import transaction, connection

  with transaction.atomic():
      with connection.cursor() as cursor:
          cursor.execute("SET LOCAL app.current_sede_id = %s;", [str(request.sede_id)])
      # Ejecución del ORM bajo el amparo forzoso de RLS
  ```
* **Doble Filtro en Django ORM:**
  El `SedeScopedManager` inyecta automáticamente `filter(sede_id=request.sede_id)` en la consulta. Incluso si un programador comete un error en el ORM, la política RLS en PostgreSQL descarta las filas a nivel de kernel de base de datos.

---

### Vector 2: Condición de Carrera en Asignación de Carnets (TOCTOU)
* **Objetivo del Atacante:** Dos recepcionistas (o un atacante enviando ráfagas de requests concurrentes) asignan simultáneamente el carnet `CEN-042` a dos personas distintas, permitiendo que un intruso ingrese con un carnet "fantasma" sin trazabilidad.

#### 🎯 Cómo lo atacaría un hacker:
El atacante envía 50 peticiones HTTP concurrentes al endpoint `/api/sedes/{id}/visitas/{id}/check-in/` con el mismo `carnet_id`. Si el backend hace:
```python
# VULNERABLE: Time-Of-Check to Time-Of-Use
carnet = Carnet.objects.get(id=carnet_id)
if carnet.estado == 'DISPONIBLE':
    # Ventana de milisegundos donde múltiples hilos entran aquí
    visita.carnet = carnet
    visita.save()
    carnet.estado = 'ASIGNADO'
    carnet.save()
```

#### 🛡️ Contramedidas Arquitectónicas y de Código:
* **Bloqueo Pesimista a Nivel de Fila (`SELECT FOR UPDATE`):**
  ```python
  with transaction.atomic():
      # Bloquea la fila física del carnet en PostgreSQL hasta que culmine la transacción
      carnet = Carnet.objects.select_for_update().get(id=carnet_id, sede_id=request.sede_id)
      if carnet.estado != 'DISPONIBLE':
          raise ConflictError("El carnet seleccionado acaba de ser asignado por otro operador.")
      
      carnet.estado = 'ASIGNADO'
      carnet.save(update_fields=['estado', 'actualizado_en'])
      
      visita.carnet = carnet
      visita.estado = 'EN_INSTALACIONES'
      visita.hora_entrada = timezone.now()
      visita.save()
  ```
* **Restricción de Integridad Única Condicional en Base de Datos:**
  ```sql
  -- Garantiza que una visita activa no pueda compartir carnet bajo ninguna circunstancia
  CREATE UNIQUE INDEX uq_visita_activa_carnet 
  ON visita (carnet_id) 
  WHERE estado = 'EN_INSTALACIONES';
  ```

---

### Vector 3: Carga de Fotografía Maliciosa (RCE, Polyglot, Bomba de Descompresión)
* **Objetivo del Atacante:** Ejecutar código remoto (RCE) en el servidor subiendo un archivo PHP/Python/Bash con extensión `.jpg`, explotar una vulnerabilidad en librerías gráficas (ImageMagick / libjpeg) mediante metadatos EXIF maliciosos, o agotar el disco/memoria (DoS).

#### 🎯 Cómo lo atacaría un hacker:
1. Subir un archivo de 2 KB que al descomprimirse en memoria ocupa 10 GB (Pixel Flood / Decompression Bomb).
2. Insertar código malicioso en los comentarios EXIF de un JPEG para ejecutar inyecciones si el servidor procesa metadatos con herramientas del sistema operativo.
3. Manipular el nombre del archivo para generar Path Traversal: `../../../../etc/cron.d/malicioso`.

#### 🛡️ Contramedidas Arquitectónicas y de Código:
1. **Rechazo de Nombres de Archivo del Cliente:** El nombre original del archivo se descarta por completo. Se genera un UUIDv4 aleatorio en el servidor.
2. **Re-encodeo Completo a Nivel de Píxel (Pixel Sanitization):** La imagen se decodifica en un mapa de bits puro en memoria y se vuelve a comprimir a WebP. Esto **destruye irrevocablemente** cualquier payload ejecutable, shellcode o metadato EXIF malicioso oculto:
   ```python
   from PIL import Image
   import io
   import uuid

   def sanitizar_y_cifrar_foto(file_obj, visitor_uuid):
       # Límite estricto de tamaño en bytes (máx 3 MB)
       if file_obj.size > 3 * 1024 * 1024:
           raise ValidationError("Archivo excede el límite permitido de 3 MB")

       # Verificación de encabezados reales y dimensiones
       img = Image.open(file_obj)
       img.verify() # Valida integridad del formato
       
       file_obj.seek(0)
       img = Image.open(file_obj)
       
       # Prevenir Pixel Flood / Decompression Bombs
       if img.width > 2560 or img.height > 1440:
           img.thumbnail((1280, 720)) # Redimensión forzosa
       
       # Convertir a RGB y guardar en nuevo buffer WebP (elimina EXIF completamente)
       buffer_salida = io.BytesIO()
       img.convert("RGB").save(buffer_salida, format="WEBP", quality=85)
       raw_bytes = buffer_salida.getvalue()

       # Cifrado AES-256-GCM antes de escribir al disco
       return cifrar_aes_gcm(raw_bytes, visitor_uuid)
   ```
3. **Almacenamiento Cifrado Fuera del Webroot:** Las fotos se almacenan en un volumen sin permisos de ejecución (`noexec`) al que Nginx no tiene acceso directo. Solo el endpoint de Django puede servir la imagen tras descifrarla en memoria y validar privilegios RBAC.

---

### Vector 4: Fraude de Peaje (Toll Fraud), DoS y Bombardeo por WhatsApp
* **Objetivo del Atacante:** Aprovecharse de las alertas automáticas para:
  1. Registrar números internacionales premium o de tarificación especial para defraudar económicamente a la empresa.
  2. Usar el sistema como plataforma de spam / acoso telefónico a terceros mediante pre-registros no autorizados.
  3. Agotar la cuota de la API de Meta WhatsApp, provocando denegación de servicio (DoS) a la operación legítima.

#### 🎯 Cómo lo atacaría un hacker:
Un script automatizado realiza 1,000 pre-registros con números telefónicos de víctimas o números con tarifas elevadas, dejando que los carnets "vencidos" disparen mensajes continuos.

#### 🛡️ Contramedidas Arquitectónicas y de Código:
1. **Validación Sintáctica E.164 y Lista Blanca de Prefijos:**
   * Solo se permiten números validados con prefijos geográficos autorizados (por ejemplo, Venezuela `+58`, descartando satelitales, 900 o países de alto riesgo de fraude).
2. **Requisito Criptográfico de Consentimiento:**
   * No se programa ninguna alerta si `consentimiento_datos = false`. En pre-registro se audita la IP de origen y firma temporal.
3. **Plantillas Rígidas sin Inyección de Texto Libre:**
   * La API de Meta prohíbe el envío de texto libre no verificado. Solo se utilizan plantillas pre-aprobadas de categoría `Utility` donde los parámetros son estrictamente alfanuméricos:
     * `{{1}}`: Nombre del visitante (filtrado contra caracteres de control).
     * `{{2}}`: Número de carnet (formato `^[A-Z0-9-]{1,15}$`).
4. **Rate Limiting y Circuit Breaker en Rust:**
   * Máximo 1 mensaje por visita cada 4 horas.
   * Límite global por sede (ej. máx 50 mensajes/hora). Si se supera, el motor Rust frena y alerta a seguridad.

---

### Vector 5: Falsificación, Replay y Secuestro de Tokens JWT
* **Objetivo del Atacante:** Reutilizar tokens de sesión robados mediante ataques XSS, forzar bypass con `alg: none`, o continuar usando un token tras el despido de un empleado.

#### 🎯 Cómo lo atacaría un hacker:
1. Robar el `accessToken` almacenado en `localStorage`.
2. Alterar el payload del token JWT cambiando `"rol": "recepcion"` por `"rol": "super_admin"` y cambiando la firma a `none`.

#### 🛡️ Contramedidas Arquitectónicas y de Código:
1. **Firma Asimétrica Robusta:**
   * Se prohíbe el uso de HMAC simétrico compartido. Se utiliza firma asimétrica **Ed25519** o **RS256**. El backend privado firma con la clave privada; los microservicios solo leen con la clave pública.
2. **Ciclo de Vida Ultra-Corto y Rotación de Refresh Tokens (RTR):**
   * `access_token`: Expiración a los **15 minutos**.
   * `refresh_token`: Almacenado en Cookie segura con flags `HttpOnly; Secure; SameSite=Strict`. Cada uso de un refresh token invalida el anterior e issuea un par nuevo.
3. **Lista Negra Inmediata en Redis (JTI Revocation):**
   * Cada token contiene un UUID único (`jti`). Al hacer logout o cambiar roles, el `jti` se añade a un SET en Redis con un TTL igual al tiempo remanente de vida del token. El middleware valida que el `jti` no esté revocado.

---

### Vector 6: Evasión de Kiosco Físico y Manipulación de Terminal
* **Objetivo del Atacante:** Un visitante esperando en recepción aprovecha un descuido del recepcionista para abrir Developer Tools (F12), inyectar scripts, leer fichas de otros visitantes o salir del navegador.

#### 🛡️ Contramedidas Técnicas:
1. **Políticas de Seguridad en Navegador (CSP Estricto):**
   ```http
   Content-Security-Policy: default-src 'self'; script-src 'self'; img-src 'self' data: blob:; connect-src 'self' wss:; object-src 'none'; frame-ancestors 'none';
   ```
2. **Auto-Bloqueo por Inactividad:**
   * La aplicación en React incluye un temporizador de inactividad que bloquea la pantalla tras 3 minutos sin interacción de mouse/teclado, exigiendo el PIN o contraseña del recepcionista.
3. **Modo Kiosco OS:**
   * El navegador se ejecuta con flags `--kiosk --disable-pinch --no-context-menu` en tablets dedicadas, con teclas especiales bloqueadas (Alt+Tab, F11, Ctrl+Shift+I).

---

### Vector 7: Alteración y Borrado de Registros de Auditoría
* **Objetivo del Atacante:** Un empleado cómplice o un atacante con acceso a la base de datos elimina los registros de entrada de un visitante para ocultar su presencia física durante un robo o incidente.

#### 🛡️ Contramedidas a Nivel de Base de Datos:
1. **Tabla de Auditoría de Solo Inserción (Append-Only):**
   ```sql
   -- El usuario de la aplicación Django SOLO tiene permisos INSERT y SELECT sobre auditoria
   GRANT INSERT, SELECT ON TABLE auditoria TO scgv_app_user;
   REVOKE UPDATE, DELETE, TRUNCATE ON TABLE auditoria FROM scgv_app_user;
   ```
2. **Trigger Inviolable en PostgreSQL:**
   ```sql
   CREATE OR REPLACE FUNCTION bloquear_modificacion_auditoria()
   RETURNS TRIGGER AS $$
   BEGIN
       RAISE EXCEPTION 'CRITICAL SECURITY VIOLATION: Los registros de auditoría son inmutables.';
   END;
   $$ LANGUAGE plpgsql;

   CREATE TRIGGER trg_inmutabilidad_auditoria
   BEFORE UPDATE OR DELETE ON auditoria
   FOR EACH ROW EXECUTE FUNCTION bloquear_modificacion_auditoria();
   ```

---

## 3. Matriz de Criptografía Aplicada

| Componente | Dato Protegido | Algoritmo / Mecanismo | Manejo de Llaves |
| :--- | :--- | :--- | :--- |
| **Fotografías Faciales** | Imagen facial biométrica | AES-256-GCM con Vector de Inicialización (IV) aleatorio por archivo. | Envelope Encryption: Llave maestra vía KMS / Env Var; llave derivada por UUID de visitante. |
| **Contraseñas de Usuarios** | Credenciales de login | Argon2id (`time_cost=3`, `memory_cost=65536`, `parallelism=4`). | Sal aleatoria criptográfica por cada usuario. |
| **Tokens de WhatsApp API** | Token de Meta por sede | AES-256-GCM en tabla `configuracion_sede`. | Cifrado a nivel de ORM con clave privada del clúster. |
| **Sesiones y Tokens** | JWT Access / Refresh | Asimétrico RS256 / Ed25519. | Par de claves pública/privada; rotación semestral programada. |
| **Tráfico en Red** | API REST, WebSocket, DB | TLS 1.3 con curvas elípticas seguras (X25519). | Certificados gestionados con renovación automática. |

---

## 4. Auditoría de Seguridad Automatizada en el Pipeline (CI/CD)

Todo commit o pull request debe superar obligatoriamente los siguientes filtros de seguridad automatizados:
1. **SAST (Static Application Security Testing):**
   * Backend: `bandit -r apps/` (Python) y `cargo audit` / `cargo clippy` (Rust).
   * Frontend: `eslint-plugin-security` (TypeScript).
2. **SCA (Software Composition Analysis):**
   * `pip-audit` para dependencias de Python.
   * `npm audit --audit-level=high` para paquetes Node.
3. **Pruebas de Aislamiento Multi-Tenant (RLS Breach Test):**
   * Suite de pruebas unitarias que intenta deliberadamente consultar datos de una sede sin el header `X-Sede-Id` o con credenciales de otra sede. Si la consulta devuelve algún registro, el build falla automáticamente.
4. **DAST & Fuzzing (Dinámico):**
   * Escaneo periódico de endpoints con OWASP ZAP contra entorno de staging.
