import winreg
import os
import sys
import json

PROTOCOL = "vdm"
NATIVE_HOST_NAME = "com.vdm.downloader"

def get_app_path():
    # The absolute path to app.py
    current_dir = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(current_dir, "app.py")

def get_python_exe():
    return sys.executable

def install_protocol():
    app_path = get_app_path()
    python_exe = get_python_exe()
    
    # Command to run when vdm:// is accessed
    command = f'"{python_exe}" "{app_path}" "%1"'
    
    try:
        # Create HKCU\Software\Classes\vdm
        key_path = f"Software\\Classes\\{PROTOCOL}"
        key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, key_path)
        winreg.SetValueEx(key, "", 0, winreg.REG_SZ, "URL:VDM Download Protocol")
        winreg.SetValueEx(key, "URL Protocol", 0, winreg.REG_SZ, "")
        winreg.CloseKey(key)

        # Create shell\open\command
        cmd_path = f"{key_path}\\shell\\open\\command"
        cmd_key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, cmd_path)
        winreg.SetValueEx(cmd_key, "", 0, winreg.REG_SZ, command)
        winreg.CloseKey(cmd_key)
        
        print(f"✅ Success: Installed 'vdm://' protocol handler!")
        print(f"Command configured: {command}")
    except Exception as e:
        print(f"❌ Error during installation: {e}")

def uninstall_protocol():
    try:
        key_path = f"Software\\Classes\\{PROTOCOL}"
        # We must delete subkeys before deleting the parent key
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, f"{key_path}\\shell\\open\\command")
        except: pass
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, f"{key_path}\\shell\\open")
        except: pass
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, f"{key_path}\\shell")
        except: pass
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key_path)
        except: pass
        
        print(f"🧹 Success: Uninstalled 'vdm://' protocol handler from the System.")
    except Exception as e:
        print(f"❌ Error during uninstallation: {e}")

def get_native_host_bat_path():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "native_host.bat")

def get_native_host_manifest_path():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "com.vdm.downloader.json")

def find_extension_ids():
    """Scan Chrome and Edge profiles for the VDM extension ID.

    Checks both the Extensions folder (packed) and Preferences file
    (catches unpacked 'Load unpacked' developer extensions).
    """
    VDM_NAME = "VDM - Video Download Manager"
    app_data = os.environ.get('LOCALAPPDATA', '')
    found = []

    for user_data in [
        os.path.join(app_data, 'Google', 'Chrome', 'User Data'),
        os.path.join(app_data, 'Microsoft', 'Edge', 'User Data'),
    ]:
        if not os.path.isdir(user_data):
            continue
        try:
            profiles = os.listdir(user_data)
        except Exception:
            continue

        for profile in profiles:
            profile_dir = os.path.join(user_data, profile)

            # Method 1: scan Extensions folder for packed/installed extensions
            ext_base = os.path.join(profile_dir, 'Extensions')
            if os.path.isdir(ext_base):
                try:
                    for ext_id in os.listdir(ext_base):
                        ext_dir = os.path.join(ext_base, ext_id)
                        if not os.path.isdir(ext_dir):
                            continue
                        try:
                            for version in os.listdir(ext_dir):
                                mf = os.path.join(ext_dir, version, 'manifest.json')
                                if not os.path.isfile(mf):
                                    continue
                                try:
                                    with open(mf, encoding='utf-8') as f:
                                        data = json.load(f)
                                    if data.get('name') == VDM_NAME and ext_id not in found:
                                        found.append(ext_id)
                                except Exception:
                                    pass
                        except Exception:
                            pass
                except Exception:
                    pass

            # Method 2: scan Preferences JSON for unpacked extensions
            prefs_path = os.path.join(profile_dir, 'Preferences')
            if os.path.isfile(prefs_path):
                try:
                    with open(prefs_path, encoding='utf-8', errors='ignore') as f:
                        prefs = json.load(f)
                    settings = prefs.get('extensions', {}).get('settings', {})
                    for ext_id, ext_data in settings.items():
                        # Unpacked extensions store their source path here
                        path = ext_data.get('path', '')
                        manifest = ext_data.get('manifest', {})
                        name = manifest.get('name', '') if isinstance(manifest, dict) else ''
                        if (name == VDM_NAME or 'VideoDownloadManager' in path or
                                'VDM' in os.path.basename(path)):
                            if ext_id not in found:
                                found.append(ext_id)
                except Exception:
                    pass

    return found

def install_native_messaging():
    python_exe = get_python_exe()
    current_dir = os.path.dirname(os.path.abspath(__file__))
    bat_path = get_native_host_bat_path()
    manifest_path = get_native_host_manifest_path()

    print("\nScanning for VDM extension in Chrome/Edge profiles...")
    ext_ids = find_extension_ids()

    if ext_ids:
        print(f"Found extension ID(s): {', '.join(ext_ids)}")
    else:
        print("Extension not found automatically.")
        print("\nPlease load the extension in your browser first:")
        print("  1. Go to chrome://extensions (or edge://extensions)")
        print("  2. Enable Developer mode")
        print('  3. Click "Load unpacked" and select the "browser" folder')
        print("  4. Copy the Extension ID shown below the extension name")
        ext_id = input("\nEnter Extension ID (or press ENTER to cancel): ").strip()
        if not ext_id:
            print("Cancelled.")
            return
        ext_ids = [ext_id]

    allowed_origins = [f"chrome-extension://{eid}/" for eid in ext_ids]

    # Write native_host.bat wrapper (Chrome requires an executable, not a .py file)
    native_script = os.path.join(current_dir, "native_host.py")
    with open(bat_path, 'w') as f:
        f.write(f'@echo off\n"{python_exe}" "{native_script}"\n')

    # Write the native messaging manifest JSON
    manifest = {
        "name": NATIVE_HOST_NAME,
        "description": "VDM Download Manager Native Host",
        "path": bat_path,
        "type": "stdio",
        "allowed_origins": allowed_origins
    }
    with open(manifest_path, 'w') as f:
        json.dump(manifest, f, indent=2)

    # Register in Windows registry for Chrome and Edge
    try:
        for reg_key in [
            rf"Software\Google\Chrome\NativeMessagingHosts\{NATIVE_HOST_NAME}",
            rf"Software\Microsoft\Edge\NativeMessagingHosts\{NATIVE_HOST_NAME}",
        ]:
            k = winreg.CreateKey(winreg.HKEY_CURRENT_USER, reg_key)
            winreg.SetValueEx(k, "", 0, winreg.REG_SZ, manifest_path)
            winreg.CloseKey(k)

        print(f"\n✅ Native messaging installed!")
        print(f"   Manifest: {manifest_path}")
        print(f"   Extension ID(s): {', '.join(ext_ids)}")
        print("\nRestart your browser, then click Download in VDM extension.")
    except Exception as e:
        print(f"❌ Registry error: {e}")

def uninstall_native_messaging():
    for reg_key in [
        rf"Software\Google\Chrome\NativeMessagingHosts\{NATIVE_HOST_NAME}",
        rf"Software\Microsoft\Edge\NativeMessagingHosts\{NATIVE_HOST_NAME}",
    ]:
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, reg_key)
        except Exception:
            pass

    for path in [get_native_host_bat_path(), get_native_host_manifest_path()]:
        try:
            if os.path.exists(path):
                os.remove(path)
        except Exception:
            pass

    print("✅ Native messaging uninstalled.")


if __name__ == "__main__":
    # Non-interactive mode for install.bat
    if "--setup-native" in sys.argv:
        install_native_messaging()
        input("\nPress ENTER to close...")
        sys.exit(0)

    print("========================================")
    print("      VDM Auto-Launch Setup tool        ")
    print("========================================")
    print("1. Install protocol handler (vdm://)")
    print("2. Uninstall protocol handler")
    print("3. Install native messaging (browser extension)")
    print("4. Uninstall native messaging")
    choice = input("Enter choice (1-4): ").strip()

    if choice == "1":
        install_protocol()
    elif choice == "2":
        uninstall_protocol()
    elif choice == "3":
        install_native_messaging()
    elif choice == "4":
        uninstall_native_messaging()
    else:
        print("Invalid choice. Exiting.")

    input("\nPress ENTER to close...")
