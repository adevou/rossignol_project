# Sécurité & JWT

## Authentification JWT

Le module implémente un **JWT custom HS256** sans dépendance externe.

### Génération

1. Header `{ alg: HS256, typ: JWT }`
2. Payload avec `iat`, `exp`, `jti`, `type` (admin/client)
3. Signature HMAC-SHA256 avec clé secrète
4. Token persisté en base (`rossignol.jwt.token`)

### Durées de validité

| Type | Durée |
|------|-------|
| Admin | 24 heures |
| Client | 7 jours |

### Vérification

À chaque requête protégée (`@jwt_required`) :

1. Extraction `Authorization: Bearer <token>`
2. Vérification signature HMAC
3. Vérification expiration (`exp`)
4. Vérification token non révoqué en base
5. Injection `request.jwt_payload`

### Révocation

- `POST /auth/logout` → `is_revoked = True`
- `POST /auth/refresh` → ancien token révoqué, nouveau émis
- Cron `cleanup_expired_tokens` - méthode existante, **cron non enregistré**

### Clé secrète

Stockée dans `ir.config_parameter` (`rossignol_booking.jwt_secret`). Générée automatiquement au premier usage.

> ⚠️ La variable `JWT_SECRET_KEY` dans docker-compose n'est **pas encore branchée** au code.

## CORS

Gestion centralisée via `CORSManager` dans `controllers/main.py`.

### Modes

| Environnement | Comportement |
|---------------|--------------|
| `RUNNING_ENV=development` | `Access-Control-Allow-Origin: *` |
| Production | Whitelist stricte par origin |

### Sources de configuration

1. `ir.config_parameter` → `cors_allowed_origins`
2. Variable d'environnement `CORS_ALLOWED_ORIGINS`
3. Flag `CORS_ALLOW_ALL=true` (dev uniquement)

### Origins production prévues

- `https://rossignol-karaoke.com`
- `https://www.rossignol-karaoke.com`

### Nginx (production)

CORS également géré dans `config/nginx/rossignol.conf` avec rate limiting :

| Zone | Limite |
|------|--------|
| `api` | 30 req/s |
| `auth` | 5 req/min |
| `general` | 60 req/s |

## Sécurité des endpoints

| Mesure | Statut |
|--------|--------|
| CSRF désactivé sur API (`csrf=False`) | ✅ Nécessaire pour API REST |
| Routes publiques en `sudo()` | ⚠️ Accès contrôlé par validation métier |
| Blocage `/xmlrpc` et `/web/database` (Nginx) | ✅ En production |
| Headers sécurité (HSTS, X-Frame-Options…) | ✅ Config Nginx |
| Rate limiting | ✅ Config Nginx |

## Recommandations production

1. Générer JWT secret : `openssl rand -hex 32`
2. Changer `admin_passwd` dans `config/odoo.conf`
3. Changer mots de passe PostgreSQL et Redis
4. Ne pas commiter `.env.production`
5. Activer HTTPS avec Let's Encrypt
6. Implémenter OTP pour login client
7. Brancher Redis pour cache tokens (optionnel)