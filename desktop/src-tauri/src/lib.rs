use std::sync::Mutex;

use tauri::{Manager, RunEvent};
use tauri_plugin_shell::{process::CommandChild, ShellExt};

/// The packaged backend (dashboard-backend.exe) while it runs.
struct Backend(Mutex<Option<CommandChild>>);

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
  let app = tauri::Builder::default()
    .plugin(tauri_plugin_shell::init())
    .plugin(tauri_plugin_notification::init())
    .setup(|app| {
      if cfg!(debug_assertions) {
        app.handle().plugin(
          tauri_plugin_log::Builder::default()
            .level(log::LevelFilter::Info)
            .build(),
        )?;
      }

      // Start the backend; it keeps its database, token and keys in this app's data folder
      let data_dir = app.path().app_data_dir()?;
      std::fs::create_dir_all(&data_dir)?;
      let (_output, child) = app
        .shell()
        .sidecar("dashboard-backend")?
        .env("DASHBOARD_HOME", &data_dir)
        // The backend exits when this app ends, even if it's killed or crashes
        .env("DASHBOARD_PARENT_PID", std::process::id().to_string())
        .spawn()?;
      app.manage(Backend(Mutex::new(Some(child))));
      Ok(())
    })
    .build(tauri::generate_context!())
    .expect("error while building tauri application");

  app.run(|app_handle, event| {
    if let RunEvent::Exit = event {
      // Closing the app stops the backend too
      if let Some(child) = app_handle.state::<Backend>().0.lock().unwrap().take() {
        let _ = child.kill();
      }
    }
  });
}