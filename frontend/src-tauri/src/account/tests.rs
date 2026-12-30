use super::*;

fn set_cookie(headers: &mut header::HeaderMap, input: &str) {
    headers.append(header::SET_COOKIE, HeaderValue::from_str(input).unwrap());
}

#[test]
fn accepts_server_cookies_for_the_pinned_https_site() {
    let mut headers = header::HeaderMap::new();
    set_cookie(
        &mut headers,
        "XSRF-TOKEN=csrf; Max-Age=3600; Path=/; SameSite=lax; Secure",
    );
    set_cookie(
        &mut headers,
        "__Host-smc-session=session; HttpOnly; Max-Age=3600; Path=/; SameSite=lax; Secure",
    );
    let (csrf, session) = cookies(&headers, true).unwrap();
    assert_eq!(csrf, "csrf");
    assert_eq!(
        session,
        Some(("__Host-smc-session".to_owned(), "session".to_owned()))
    );
    assert!(secret_header("sensitive").unwrap().is_sensitive());
}

#[test]
fn production_never_accepts_development_or_expired_session_cookies() {
    let mut headers = header::HeaderMap::new();
    set_cookie(
        &mut headers,
        "XSRF-TOKEN=csrf; Max-Age=3600; Path=/; SameSite=lax; Secure",
    );
    for cookie in [
        "smc-session=session; HttpOnly; Max-Age=3600; Path=/; SameSite=lax",
        "__Host-smc-session=session; Max-Age=3600; Path=/; SameSite=lax; Secure",
        "__Host-smc-session=session; HttpOnly; Max-Age=0; Path=/; SameSite=lax; Secure",
        "__Host-smc-session=session; HttpOnly; Max-Age=3600; Path=/; SameSite=lax; Secure; Domain=example.org",
    ] {
        set_cookie(&mut headers, cookie);
    }
    assert!(cookies(&headers, true).unwrap().1.is_none());
}

#[test]
fn sync_accepts_only_the_four_contract_routes() {
    let data = json!({"revision": 1});
    for path in ["/api/v1/sync/items", "/api/v1/sync/media"] {
        assert_eq!(
            sync_method("POST", path, Some(&data)).unwrap(),
            Method::POST
        );
        assert!(sync_method("POST", path, None).is_err());
    }
    for path in [
        "/api/v1/sync",
        "/api/v1/sync/media/11111111-2222-3333-4444-555555555555",
    ] {
        assert_eq!(sync_method("GET", path, None).unwrap(), Method::GET);
        assert!(sync_method("GET", path, Some(&data)).is_err());
    }
    assert!(sync_method("GET", "/api/v1/sync/media/missing", None).is_err());
    assert!(sync_method("POST", LOGOUT, Some(&data)).is_err());
    assert!(sync_method("GET", ME, None).is_err());
}

#[test]
fn only_sync_conflicts_return_details() {
    let body = json!({"detail":{"code":"SYNC_CONFLICT","revision":2}});
    assert_eq!(
        Failure::server(409, &body, true).detail.unwrap()["revision"],
        2
    );
    assert!(Failure::server(409, &body, false).detail.is_none());
    let failure = Failure::server(
        401,
        &json!({"detail":{"code":"AUTH_INVALID_CREDENTIALS","input":"unavailable"}}),
        false,
    );
    assert_eq!(failure.status, 401);
    assert_eq!(failure.code, "AUTH_INVALID_CREDENTIALS");
    assert!(failure.detail.is_none());
    assert!(
        Failure::server(422, &json!({"detail":[{"input":"malformed"}]}), true)
            .detail
            .is_none()
    );
}

#[test]
fn transport_is_fixed_at_build_time() {
    #[cfg(feature = "sync-loopback")]
    assert_eq!(SITE, "http://127.0.0.1:24946");
    #[cfg(not(feature = "sync-loopback"))]
    assert_eq!(SITE, "https://omaverstas.com");
}

#[cfg(all(feature = "sync-loopback", target_os = "macos"))]
#[test]
#[ignore = "Requires explicit local QA server and an isolated test account"]
fn mac_keychain_round_trip_with_local_api() {
    let fixture = std::env::var("OMA_QA_LOGIN_PATH").expect("supply a synthetic login fixture");
    let input: Value = serde_json::from_slice(&std::fs::read(fixture).unwrap()).unwrap();
    let email = input["mobile"]["email"].as_str().unwrap().to_owned();
    let password = input["mobile"]["password"].as_str().unwrap().to_owned();
    let store: std::sync::Arc<keyring_core::CredentialStore> =
        apple_native_keyring_store::keychain::Store::new().unwrap();
    let label = format!(
        "com.omaverstas.client.account.local-test.{}",
        std::process::id()
    );
    let key = || Entry::new_in_store(&store, &label, SITE).unwrap();
    assert!(read_session(&key()).unwrap().is_none());
    tauri::async_runtime::block_on(async {
        let api = client().unwrap();
        let (profile, session) = sign_in(&api, email, password).await.unwrap();
        save_session(&key(), &session).unwrap();
        let restored = read_session(&key()).unwrap().unwrap();
        clear_session(&key()).unwrap();
        assert!(read_session(&key()).unwrap().is_none());
        let current = authenticated(&api, &restored, Method::GET, ME, None)
            .await
            .unwrap();
        assert!(owner(&current).unwrap() == owner(&profile).unwrap());
        assert!(owner(&current).unwrap() == restored.owner);
        let remote = authenticated(&api, &restored, Method::POST, LOGOUT, Some(&json!({})))
            .await
            .unwrap();
        assert_eq!(remote["code"], "AUTH_LOGGED_OUT");
    });
}
