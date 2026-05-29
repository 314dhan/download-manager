import winreg
import os
import sys

# Define the protocol name
PROTOCOL = "vdm"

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

if __name__ == "__main__":
    print("========================================")
    print("      VDM Auto-Launch Setup tool        ")
    print("========================================")
    print("1. Install (Add to Chrome/Windows)")
    print("2. Uninstall (Remove from Windows)")
    choice = input("Enter choice (1/2): ").strip()
    
    if choice == "1":
        install_protocol()
    elif choice == "2":
        uninstall_protocol()
    else:
        print("Invalid choice. Exiting.")
        
    input("\nPress ENTER to close...")
