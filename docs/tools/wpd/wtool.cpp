// wtool.cpp - minimal WPD/MTP command line helper for managing files on the connected Switch (DBI MTP responder).
// Usage:
//   wtool list <parentObjectId>
//   wtool delete <objectId> [<objectId> ...]
//   wtool rename <objectId> <newname>
// Build (x64 Native Tools prompt):
//   cl /nologo /W3 /EHsc /DUNICODE /D_UNICODE wtool.cpp /link PortableDeviceGuids.lib ole32.lib
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <initguid.h>
#include <portabledeviceapi.h>
#include <portabledevice.h>
#include <wrl/client.h>
#include <cstdio>
#include <string>
#include <vector>

using Microsoft::WRL::ComPtr;

static std::wstring HrStr(HRESULT hr) {
    wchar_t buf[64];
    swprintf_s(buf, L"0x%08X", (unsigned)hr);
    return buf;
}

static bool GetStringProp(IPortableDeviceValues* pv, const PROPERTYKEY& key, std::wstring& out) {
    LPWSTR s = nullptr;
    if (SUCCEEDED(pv->GetStringValue(key, &s)) && s) {
        out = s;
        CoTaskMemFree(s);
        return true;
    }
    return false;
}

static std::wstring GetObjectString(IPortableDeviceContent* content, LPCWSTR objectId, const PROPERTYKEY& key) {
    ComPtr<IPortableDeviceProperties> props;
    ComPtr<IPortableDeviceValues> vals;
    std::wstring res;
    if (!content || !objectId) return res;
    if (FAILED(content->Properties(props.GetAddressOf())) || !props) return res;
    if (FAILED(props->GetValues(objectId, nullptr, vals.GetAddressOf())) || !vals) return res;
    GetStringProp(vals.Get(), key, res);
    return res;
}

static int ListChildren(IPortableDeviceContent* content, LPCWSTR parentId) {
    ComPtr<IEnumPortableDeviceObjectIDs> e;
    if (!content) return 2;
    HRESULT hr = content->EnumObjects(0, parentId, nullptr, e.GetAddressOf());
    if (FAILED(hr) || !e) {
        wprintf(L"EnumObjects failed for %s hr=%s\n", parentId, HrStr(hr).c_str());
        return 1;
    }
    ULONG fetched = 0;
    LPWSTR ids[64];
    int n = 0;
    HRESULT nh;
    while (SUCCEEDED(nh = e->Next(64, ids, &fetched)) && fetched > 0) {
        for (ULONG i = 0; i < fetched; i++) {
            if (!ids[i]) continue;
            fwprintf(stdout, L"id=%s ", ids[i]);
            fflush(stdout);
            std::wstring name = GetObjectString(content, ids[i], WPD_OBJECT_NAME);
            std::wstring orig = GetObjectString(content, ids[i], WPD_OBJECT_ORIGINAL_FILE_NAME);
            std::wstring size;
            // Some objects only carry the original file name, or neither
            wprintf(L"name=[%s] orig=[%s]\n", name.c_str(), orig.c_str());
            fflush(stdout);
            CoTaskMemFree(ids[i]);
            n++;
        }
        fetched = 0;
    }
    wprintf(L"-- %d objects under %s (enum hr=%s)\n", n, parentId, HrStr(nh).c_str());
    return 0;
}

static int DeleteObjects(IPortableDeviceContent* content, int argc, wchar_t** argv) {
    ComPtr<IPortableDevicePropVariantCollection> col;
    HRESULT hr = CoCreateInstance(CLSID_PortableDevicePropVariantCollection, nullptr, CLSCTX_INPROC_SERVER, IID_PPV_ARGS(&col));
    if (FAILED(hr)) { wprintf(L"CoCreate PropVariantCollection failed %s\n", HrStr(hr).c_str()); return 2; }
    for (int i = 0; i < argc; i++) {
        PROPVARIANT pv;
        PropVariantInit(&pv);
        pv.vt = VT_LPWSTR;
        pv.pwszVal = argv[i];
        col->Add(&pv);
    }
    ComPtr<IPortableDevicePropVariantCollection> results;
    hr = content->Delete(PORTABLE_DEVICE_DELETE_NO_RECURSION, col.Get(), &results);
    wprintf(L"Delete hr=%s\n", HrStr(hr).c_str());
    if (results) {
        DWORD count = 0;
        results->GetCount(&count);
        for (DWORD i = 0; i < count; i++) {
            PROPVARIANT pv;
            PropVariantInit(&pv);
            if (SUCCEEDED(results->GetAt(i, &pv))) {
                if (pv.vt == VT_LPWSTR && pv.pwszVal) wprintf(L"  result: %s\n", pv.pwszVal);
                else wprintf(L"  result vt=%u\n", pv.vt);
                PropVariantClear(&pv);
            }
        }
    }
    return SUCCEEDED(hr) ? 0 : 1;
}

static int RenameObject(IPortableDeviceContent* content, LPCWSTR objectId, LPCWSTR newName) {
    ComPtr<IPortableDeviceProperties> props;
    HRESULT hr = content->Properties(&props);
    if (FAILED(hr)) { wprintf(L"Properties failed %s\n", HrStr(hr).c_str()); return 2; }
    ComPtr<IPortableDeviceValues> vals;
    hr = CoCreateInstance(CLSID_PortableDeviceValues, nullptr, CLSCTX_INPROC_SERVER, IID_PPV_ARGS(&vals));
    if (FAILED(hr)) { wprintf(L"CoCreate Values failed %s\n", HrStr(hr).c_str()); return 2; }
    vals->SetStringValue(WPD_OBJECT_NAME, newName);
    vals->SetStringValue(WPD_OBJECT_ORIGINAL_FILE_NAME, newName);
    ComPtr<IPortableDeviceValues> results;
    hr = props->SetValues(objectId, vals.Get(), &results);
    wprintf(L"SetValues(name+orig) hr=%s\n", HrStr(hr).c_str());
    return SUCCEEDED(hr) ? 0 : 1;
}

int wmain(int argc, wchar_t** argv) {
    if (argc < 3) { wprintf(L"usage: wtool list <id> | delete <id>... | rename <id> <name>\n"); return 2; }
    HRESULT hr = CoInitializeEx(nullptr, COINIT_MULTITHREADED);
    if (FAILED(hr)) { wprintf(L"CoInitialize failed %s\n", HrStr(hr).c_str()); return 2; }

    ComPtr<IPortableDeviceManager> mgr;
    hr = CoCreateInstance(CLSID_PortableDeviceManager, nullptr, CLSCTX_INPROC_SERVER, IID_PPV_ARGS(&mgr));
    if (FAILED(hr)) { wprintf(L"CoCreate DeviceManager failed %s\n", HrStr(hr).c_str()); return 2; }
    DWORD needed = 0;
    mgr->GetDevices(nullptr, &needed);
    std::vector<LPWSTR> ids(needed);
    if (FAILED(mgr->GetDevices(ids.data(), &needed))) { wprintf(L"GetDevices failed\n"); return 2; }
    wprintf(L"devices: %u\n", (unsigned)needed);
    std::wstring chosen;
    for (DWORD i = 0; i < needed; i++) {
        wprintf(L"  [%u] %s\n", (unsigned)i, ids[i] ? ids[i] : L"(null)");
        if (ids[i]) {
            std::wstring low(ids[i]);
            for (auto& c : low) c = towlower(c);
            if (chosen.empty() && low.find(L"vid_057e") != std::wstring::npos) chosen = ids[i];
        }
    }
    if (chosen.empty() && needed > 0 && ids[0]) chosen = ids[0];
    if (chosen.empty()) { wprintf(L"no WPD device found\n"); return 3; }
    wprintf(L"using: %s\n", chosen.c_str());

    ComPtr<IPortableDevice> dev;
    hr = CoCreateInstance(CLSID_PortableDevice, nullptr, CLSCTX_INPROC_SERVER, IID_PPV_ARGS(&dev));
    if (FAILED(hr)) { wprintf(L"CoCreate Device failed %s\n", HrStr(hr).c_str()); return 2; }
    ComPtr<IPortableDeviceValues> info;
    hr = CoCreateInstance(CLSID_PortableDeviceValues, nullptr, CLSCTX_INPROC_SERVER, IID_PPV_ARGS(&info));
    hr = dev->Open(chosen.c_str(), info.Get());
    wprintf(L"Open hr=%s\n", HrStr(hr).c_str());
    if (FAILED(hr)) return 2;
    ComPtr<IPortableDeviceContent> content;
    hr = dev->Content(&content);
    if (FAILED(hr)) { wprintf(L"Content failed %s\n", HrStr(hr).c_str()); return 2; }

    std::wstring cmd = argv[1];
    int rc = 2;
    if (cmd == L"list") rc = ListChildren(content.Get(), argv[2]);
    else if (cmd == L"delete") rc = DeleteObjects(content.Get(), argc - 2, argv + 2);
    else if (cmd == L"rename") rc = RenameObject(content.Get(), argv[2], argv[3]);
    dev->Close();
    CoUninitialize();
    return rc;
}
