use codex_switcher_lib::provider_usage::{get_provider_usage, tray_remaining, tray_value_is_stale};
use serde_json::json;

#[tokio::main]
async fn main() {
    let mode = std::env::args().nth(1).unwrap_or_default();
    for cycle in 0..2 {
        if cycle == 1 && mode == "missing" {
            let path = std::path::PathBuf::from(
                std::env::var_os("AI_USAGE_ZCODE_CREDENTIALS_FILE").unwrap(),
            );
            std::fs::write(path, "{}").unwrap();
        }
        let usages = get_provider_usage(Some(false)).await.unwrap();
        let now = chrono::Utc::now().timestamp();
        let rows: Vec<_> = usages
            .iter()
            .map(|usage| {
                json!({
                    "id": usage.id,
                    "status": usage.status,
                    "remaining": tray_remaining(usage, now),
                    "stale": tray_value_is_stale(usage, now),
                    "updated_at": usage.updated_at,
                    "error": usage.error,
                })
            })
            .collect();
        println!("{}", json!({"cycle": cycle, "usages": rows}));
    }
}
