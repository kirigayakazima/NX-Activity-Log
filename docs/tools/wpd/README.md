# wtool — minimal WPD/MTP helper

`wtool` talks to the Switch's MTP responder through the Windows Portable Devices COM API
instead of the shell. It can list, delete and rename objects on the device, which the Explorer
copy path cannot do reliably: the DBI responder refuses to overwrite an existing file with the
same name (the copy is silently ignored) and the shell's delete verb can block on a prompt.

## Build

Requires MSVC (Visual Studio Build Tools with the C++ workload) and the Windows SDK.
`build.bat` calls `vcvars64.bat`, then:

```
cl /nologo /W3 /EHsc /DUNICODE /D_UNICODE wtool.cpp /link PortableDeviceGuids.lib ole32.lib
```

## Usage

```
wtool list   <parentObjectId>          # children of an object, with name / original file name
wtool delete <objectId> [<objectId>…]  # delete objects (non-recursive)
wtool rename <objectId> <newname>      # set WPD_OBJECT_NAME and WPD_OBJECT_ORIGINAL_FILE_NAME
```

The device is chosen automatically: the first WPD device whose PnP id contains `vid_057e`
(Nintendo). Run `wtool list DEVICE` to see the storage roots (`s10001` = SD card, `s10007` =
saves, …), then walk down: `o…` ids are object ids returned by the previous `list`.

## Typical update sequence

```
wtool list DEVICE                     # find the SD card object (s10001)
wtool list s10001                     # find the "switch" folder object
wtool list <switch-id>                # find the "NX-Activity-Log" folder object
wtool list <activity-log-id>          # find export.json / NX-Activity-Log.nro objects

# 1. upload the new nro as NX-Activity-Log.new.nro with Explorer (copy into the folder)
# 2. delete the old nro and the temporary upload, then rename the new one
wtool delete <old-nro-id>
wtool rename <new-nro-id> NX-Activity-Log.nro
```

Deleting is irreversible; keep a copy of the previous `.nro` before replacing it.
