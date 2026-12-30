//! Bridge between the bundled UI and the site's server-managed sessions.
//! Only the native client can access the cookie pair. Host, verbs, routes,
//! origin and headers are not configurable by the WebView.
use cookie::{Cookie, SameSite};
use keyring_core::{Entry, Error as VaultError};
use reqwest::{
    Client, Method, Response,
    header::{self, HeaderValue},
};
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use std::time::Duration;
use tauri::State;
use tokio::sync::Mutex;
use uuid::Uuid;

#[cfg(not(feature = "sync-loopback"))]
const SITE: &str = "https://omaverstas.com";
#[cfg(feature = "sync-loopback")]
const SITE: &str = "http://127.0.0.1:24946";
const VAULT_SERVICE: &str = "com.omaverstas.client.account.v1";
const AUTH_LIMIT: usize = 64 * 1024;
const SYNC_LIMIT: usize = 28 * 1024 * 1024;
const LOGIN: &str = "/api/v1/auth/login";
const ME: &str = "/api/v1/auth/me";
const LOGOUT: &str = "/api/v1/auth/logout";
const CSRF: &str = "/api/v1/auth/csrf";

// Serialize account changes with sync, including the owner check and any
// invalidation of the stored session after the response.
#[derive(Default)]
pub struct Account(Mutex<()>);

#[derive(Debug, Serialize)]
pub struct Failure {
    status: u16,
    code: String,
    detail: Option<Value>,
}

type Answer<T> = Result<T, Failure>;

impl Failure {
    fn new(status: u16, code: &str) -> Self {
        Self {
            status,
            code: code.to_owned(),
            detail: None,
        }
    }

    fn protocol() -> Self {
        Self::new(502, "NATIVE_INVALID_RESPONSE")
    }

    fn unavailable(_: reqwest::Error) -> Self {
        Self::new(0, "NATIVE_OFFLINE")
    }

    fn expired() -> Self {
        Self::new(401, "AUTH_SESSION_EXPIRED")
    }

    fn storage() -> Self {
        Self::new(0, "NATIVE_STORAGE")
    }

    fn server(status: u16, body: &Value, sync: bool) -> Self {
        let detail = body.get("detail").unwrap_or(body);
        let code = detail
            .get("code")
            .and_then(Value::as_str)
            .filter(|s| {
                s.len() <= 96
                    && s.bytes()
                        .all(|b| b.is_ascii_uppercase() || b == b'_' || b.is_ascii_digit())
            })
            .unwrap_or("NATIVE_HTTP_ERROR");
        let mut failure = Self::new(status, code);
        // Keep auth and validation payloads out of error reports. Only sync
        // conflict information is needed by the merge screen.
        if sync && status == 409 {
            failure.detail = Some(detail.clone());
        }
        failure
    }
}

impl From<VaultError> for Failure {
    fn from(_: VaultError) -> Self {
        Self::storage()
    }
}

#[derive(Serialize, Deserialize)]
struct Session {
    owner: String,
    name: String,
    value: String,
    csrf: String,
}

// The OS store is local to this device. QA builds have a different account
// slot, even if they happen to have the same Tauri identifier as production.
#[cfg(any(
    target_os = "macos",
    target_os = "ios",
    target_os = "android",
    target_os = "windows"
))]
fn vault() -> Answer<Entry> {
    #[cfg(target_os = "android")]
    use android_native_keyring_store::Store;
    #[cfg(target_os = "macos")]
    use apple_native_keyring_store::keychain::Store;
    #[cfg(target_os = "ios")]
    use apple_native_keyring_store::protected::Store;
    #[cfg(target_os = "windows")]
    use windows_native_keyring_store::Store;
    let store: std::sync::Arc<keyring_core::CredentialStore> = Store::new()?;
    #[cfg(target_os = "ios")]
    let entry = Entry::new_in_store_with_modifiers(
        &store,
        VAULT_SERVICE,
        SITE,
        &std::collections::HashMap::from([("access-policy", "when-unlocked-this-device-only")]),
    )?;
    #[cfg(target_os = "windows")]
    let entry = Entry::new_in_store_with_modifiers(
        &store,
        VAULT_SERVICE,
        SITE,
        &std::collections::HashMap::from([("persistence", "local")]),
    )?;
    #[cfg(any(target_os = "macos", target_os = "android"))]
    let entry = Entry::new_in_store(&store, VAULT_SERVICE, SITE)?;
    Ok(entry)
}

#[cfg(not(any(
    target_os = "macos",
    target_os = "ios",
    target_os = "android",
    target_os = "windows"
)))]
fn vault() -> Answer<Entry> {
    Err(Failure::storage())
}

fn read_session(entry: &Entry) -> Answer<Option<Session>> {
    match entry.get_secret() {
        Ok(bytes) => Ok(Some(
            serde_json::from_slice(&bytes).map_err(|_| Failure::storage())?,
        )),
        Err(VaultError::NoEntry) => Ok(None),
        Err(_) => Err(Failure::storage()),
    }
}

fn save_session(entry: &Entry, session: &Session) -> Answer<()> {
    let bytes = serde_json::to_vec(session).map_err(|_| Failure::storage())?;
    Ok(entry.set_secret(&bytes)?)
}

fn clear_session(entry: &Entry) -> Answer<()> {
    match entry.delete_credential() {
        Ok(()) | Err(VaultError::NoEntry) => Ok(()),
        Err(_) => Err(Failure::storage()),
    }
}

fn client() -> Answer<Client> {
    // Pool connections for photo batches. Cookies are added per request,
    // never installed on the shared HTTP client.
    static POOL: std::sync::OnceLock<Client> = std::sync::OnceLock::new();
    if let Some(client) = POOL.get() {
        return Ok(client.clone());
    }
    let builder = Client::builder()
        .no_proxy()
        .https_only(!cfg!(feature = "sync-loopback"))
        .redirect(reqwest::redirect::Policy::none())
        .connect_timeout(Duration::from_secs(8))
        .timeout(Duration::from_secs(18));
    // Android builds have no OpenSSL dependency or Java verifier plugin.
    // Use the packaged WebPKI roots and rustls hostname verification.
    #[cfg(target_os = "android")]
    let builder = {
        let tls = rustls::ClientConfig::builder_with_provider(
            rustls::crypto::ring::default_provider().into(),
        )
        .with_safe_default_protocol_versions()
        .map_err(|_| Failure::protocol())?
        .with_root_certificates(rustls::RootCertStore::from_iter(
            webpki_roots::TLS_SERVER_ROOTS.iter().cloned(),
        ))
        .with_no_client_auth();
        builder.tls_backend_preconfigured(tls)
    };
    let client = builder.build().map_err(Failure::unavailable)?;
    Ok(POOL.get_or_init(|| client).clone())
}

fn secret_header(value: &str) -> Answer<HeaderValue> {
    let mut header = HeaderValue::from_str(value).map_err(|_| Failure::protocol())?;
    header.set_sensitive(true);
    Ok(header)
}

fn valid_cookie(cookie: &Cookie<'_>, production: bool) -> bool {
    cookie.path() == Some("/")
        && cookie.domain().is_none()
        && (!production || cookie.secure() == Some(true))
        && cookie.same_site() == Some(SameSite::Lax)
        && cookie.max_age().is_some_and(|age| age.is_positive())
        && !cookie.value().is_empty()
        && cookie
            .value()
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || matches!(b, b'_' | b'-' | b'.'))
}

fn cookies(
    headers: &header::HeaderMap,
    production: bool,
) -> Answer<(String, Option<(String, String)>)> {
    let mut csrf = None;
    let mut session = None;
    for raw in headers.get_all(header::SET_COOKIE) {
        let Ok(raw) = raw.to_str() else { continue };
        let Ok(cookie) = Cookie::parse(raw) else {
            continue;
        };
        if !valid_cookie(&cookie, production) {
            continue;
        }
        if cookie.name() == "XSRF-TOKEN" {
            csrf = Some(cookie.value().to_owned());
        } else if cookie.http_only() == Some(true)
            && (!production || cookie.name().starts_with("__Host-"))
            && cookie.name().ends_with("session")
        {
            session = Some((cookie.name().to_owned(), cookie.value().to_owned()));
        }
    }
    Ok((csrf.ok_or_else(Failure::protocol)?, session))
}

async fn read_body(mut response: Response, sync: bool) -> Answer<Value> {
    let status = response.status();
    let limit = if sync && status.is_success() {
        SYNC_LIMIT
    } else {
        AUTH_LIMIT
    };
    let mut bytes = Vec::new();
    while let Some(chunk) = response.chunk().await.map_err(Failure::unavailable)? {
        if chunk.len() > limit - bytes.len() {
            return Err(Failure::new(413, "NATIVE_RESPONSE_TOO_LARGE"));
        }
        bytes.extend_from_slice(&chunk);
    }
    let body = serde_json::from_slice(&bytes);
    if !status.is_success() {
        return Err(Failure::server(
            status.as_u16(),
            &body.unwrap_or(Value::Null),
            sync,
        ));
    }
    body.map_err(|_| Failure::protocol())
}

fn owner(profile: &Value) -> Answer<&str> {
    profile
        .get("id")
        .and_then(Value::as_str)
        .filter(|s| Uuid::try_parse(s).is_ok())
        .ok_or_else(Failure::protocol)
}

async fn sign_in(client: &Client, email: String, password: String) -> Answer<(Value, Session)> {
    let bootstrap = client
        .get(format!("{SITE}{CSRF}"))
        .send()
        .await
        .map_err(Failure::unavailable)?;
    let tokens = cookies(bootstrap.headers(), !cfg!(feature = "sync-loopback"));
    read_body(bootstrap, false).await?;
    let (csrf, _) = tokens?;
    let response = client
        .post(format!("{SITE}{LOGIN}"))
        .header(header::ORIGIN, SITE)
        .header(
            header::COOKIE,
            secret_header(&format!("XSRF-TOKEN={csrf}"))?,
        )
        .header("X-XSRF-TOKEN", secret_header(&csrf)?)
        .json(&json!({"email": email, "password": password}))
        .send()
        .await
        .map_err(Failure::unavailable)?;
    let tokens = cookies(response.headers(), !cfg!(feature = "sync-loopback"));
    let profile = read_body(response, false).await?;
    let (csrf, session) = tokens?;
    let (name, value) = session.ok_or_else(Failure::protocol)?;
    let owner = owner(&profile)?.to_owned();
    Ok((
        profile,
        Session {
            owner,
            name,
            value,
            csrf,
        },
    ))
}

async fn authenticated(
    client: &Client,
    session: &Session,
    method: Method,
    path: &str,
    body: Option<&Value>,
) -> Answer<Value> {
    let authorization = format!(
        "{}={}; XSRF-TOKEN={}",
        session.name, session.value, session.csrf
    );
    let mut request = client
        .request(method, format!("{SITE}{path}"))
        .header(header::COOKIE, secret_header(&authorization)?);
    let sync = path.starts_with("/api/v1/sync");
    if sync {
        request = request.timeout(Duration::from_secs(90));
    }
    if let Some(data) = body {
        request = request
            .header(header::ORIGIN, SITE)
            .header("X-XSRF-TOKEN", secret_header(&session.csrf)?)
            .json(data);
    }
    let response = request.send().await.map_err(Failure::unavailable)?;
    read_body(response, sync).await
}

fn sync_method(method: &str, path: &str, body: Option<&Value>) -> Answer<Method> {
    match (method, path, body) {
        ("GET", "/api/v1/sync", None) => Ok(Method::GET),
        ("GET", _, None)
            if path
                .strip_prefix("/api/v1/sync/media/")
                .is_some_and(|id| id.len() == 36 && Uuid::try_parse(id).is_ok()) =>
        {
            Ok(Method::GET)
        }
        ("POST", "/api/v1/sync/items" | "/api/v1/sync/media", Some(Value::Object(_))) => {
            Ok(Method::POST)
        }
        _ => Err(Failure::new(400, "NATIVE_INVALID_REQUEST")),
    }
}

#[tauri::command]
pub async fn account_login(
    state: State<'_, Account>,
    email: String,
    password: String,
) -> Answer<Value> {
    let _guard = state.0.lock().await;
    let entry = vault()?;
    if read_session(&entry)?.is_some() {
        return Err(Failure::new(409, "NATIVE_RESTORE_REQUIRED"));
    }
    let client = client()?;
    let (profile, session) = sign_in(&client, email, password).await?;
    if let Err(failure) = save_session(&entry, &session) {
        // Do not leave an active session created by a failed sign-in.
        let _ = authenticated(&client, &session, Method::POST, LOGOUT, Some(&json!({}))).await;
        return Err(failure);
    }
    Ok(profile)
}

#[tauri::command]
pub async fn account_restore(state: State<'_, Account>) -> Answer<Option<Value>> {
    let _guard = state.0.lock().await;
    let entry = vault()?;
    let Some(session) = read_session(&entry)? else {
        return Ok(None);
    };
    match authenticated(&client()?, &session, Method::GET, ME, None).await {
        Ok(profile) if owner(&profile)? == session.owner => Ok(Some(profile)),
        Ok(_) | Err(Failure { status: 401, .. }) => {
            clear_session(&entry)?;
            Ok(None)
        }
        Err(other) => Err(other),
    }
}

#[tauri::command]
pub async fn account_logout(state: State<'_, Account>) -> Answer<()> {
    let _guard = state.0.lock().await;
    let entry = vault()?;
    let session = read_session(&entry)?;
    clear_session(&entry)?;
    if let Some(session) = session {
        let remote = client().map_err(|_| Failure::new(0, "NATIVE_LOGOUT_OFFLINE"))?;
        match authenticated(&remote, &session, Method::POST, LOGOUT, Some(&json!({}))).await {
            Ok(_) | Err(Failure { status: 401, .. }) => {}
            Err(_) => return Err(Failure::new(0, "NATIVE_LOGOUT_OFFLINE")),
        }
    }
    Ok(())
}

#[tauri::command]
pub async fn account_sync(
    state: State<'_, Account>,
    method: String,
    path: String,
    body: Option<Value>,
    expected_user_id: String,
) -> Answer<Value> {
    let verb = sync_method(&method, &path, body.as_ref())?;
    let _guard = state.0.lock().await;
    let entry = vault()?;
    let session = read_session(&entry)?.ok_or_else(Failure::expired)?;
    if expected_user_id != session.owner {
        return Err(Failure::expired());
    }
    let result = authenticated(&client()?, &session, verb, &path, body.as_ref()).await;
    if matches!(result, Err(Failure { status: 401, .. })) {
        clear_session(&entry)?;
    }
    result
}

#[cfg(test)]
mod tests;
