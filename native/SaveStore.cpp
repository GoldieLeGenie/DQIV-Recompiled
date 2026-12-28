#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#else
#include <fcntl.h>
#include <sys/file.h>
#include <unistd.h>
#include <chrono>
#include <cstdlib>
#endif
#include "SaveStore.hpp"
#include "AssetPack.hpp"
#include <algorithm>
#include <atomic>
#include <fstream>
#include <stdexcept>
#include <string>

namespace pc {
#ifdef _WIN32
std::filesystem::path saveDirectory() {return executablePath().parent_path()/L"saves";}
std::filesystem::path defaultSavePath() {return saveDirectory()/L"dqiv_eur.sav";}
std::filesystem::path previousSaveDirectory() {
    const DWORD count=GetEnvironmentVariableW(L"LOCALAPPDATA",nullptr,0);
    if(!count) return {};
    std::wstring value(count,L'\0');
    const DWORD copied=GetEnvironmentVariableW(L"LOCALAPPDATA",value.data(),count);
    if(!copied || copied>=count) return {};
    value.resize(copied);
    return std::filesystem::path(value)/L"DQIV-PC";
}
#else
namespace {
// A folder the game can write into: it is created, then a file is tried.
bool writableDirectory(const std::filesystem::path& directory) {
    std::error_code error;
    std::filesystem::create_directories(directory,error);
    if(error || !std::filesystem::is_directory(directory)) return false;
    return access(directory.c_str(),W_OK|X_OK)==0;
}
}
// Beside the executable, as on Windows; when that folder cannot be written
// (the game installed in a system folder), in the user's data folder.
std::filesystem::path saveDirectory() {
    static const std::filesystem::path directory=[] {
        const auto beside=executablePath().parent_path()/"saves";
        if(std::filesystem::is_directory(beside) ? access(beside.c_str(),W_OK|X_OK)==0 : writableDirectory(beside)) return beside;
        std::filesystem::path base;
        if(const char* data=std::getenv("XDG_DATA_HOME"); data && *data=='/') base=data;
        else if(const char* home=std::getenv("HOME"); home && *home) base=std::filesystem::path(home)/".local"/"share";
        else return beside;
        return base/"DQIV-PC";
    }();
    return directory;
}
std::filesystem::path defaultSavePath() {return saveDirectory()/"dqiv_eur.sav";}
// No earlier version kept its files elsewhere on Linux.
std::filesystem::path previousSaveDirectory() {return {};}
#endif
namespace {
#ifdef _WIN32
struct Handle {
    HANDLE value=INVALID_HANDLE_VALUE;
    ~Handle() { if(value!=INVALID_HANDLE_VALUE) CloseHandle(value); }
};
#else
struct Descriptor {
    int value=-1;
    ~Descriptor() { if(value>=0) close(value); }
};
#endif
void checkRange(std::uint32_t offset,std::size_t count) {
    if(offset>SaveStore::size || count>SaveStore::size-offset) throw std::out_of_range("Backup range exceeds 64 KiB");
}
std::array<std::uint8_t,SaveStore::size> readImage(const std::filesystem::path& path) {
    std::ifstream stream(path,std::ios::binary|std::ios::ate);
    if(!stream || stream.tellg()!=SaveStore::size) throw std::runtime_error("Invalid save file: expected exactly 65536 bytes");
    std::array<std::uint8_t,SaveStore::size> bytes;
    stream.seekg(0);
    if(!stream.read(reinterpret_cast<char*>(bytes.data()),bytes.size())) throw std::runtime_error("Cannot read save file");
    return bytes;
}
}
SaveStore::SaveStore(std::filesystem::path path):path_(std::filesystem::absolute(std::move(path))) {
    std::filesystem::create_directories(path_.parent_path());
#ifndef _WIN32
    // One running game per save: an exclusive lock on a file beside it,
    // removed when the game ends (FILE_FLAG_DELETE_ON_CLOSE on Windows).
    auto lockPath=path_; lockPath += ".lock";
    Descriptor lock{open(lockPath.c_str(),O_RDWR|O_CREAT|O_CLOEXEC,0644)};
    if(lock.value<0 || flock(lock.value,LOCK_EX|LOCK_NB)!=0) throw std::runtime_error("Save file is in use or its directory is not writable");
    bytes_.fill(0xff);
    if(std::filesystem::exists(path_)) bytes_=readImage(path_);
    lockFile_=lock.value; lock.value=-1;
    lockPath_=lockPath;
#else
    auto lockPath=path_; lockPath += L".lock";
    Handle lock{CreateFileW(lockPath.c_str(),GENERIC_READ|GENERIC_WRITE,0,nullptr,OPEN_ALWAYS,
                          FILE_ATTRIBUTE_HIDDEN|FILE_FLAG_DELETE_ON_CLOSE,nullptr)};
    if(lock.value==INVALID_HANDLE_VALUE) throw std::runtime_error("Save file is in use or its directory is not writable");
    bytes_.fill(0xff);
    if(std::filesystem::exists(path_)) bytes_=readImage(path_);
    lock_=lock.value; lock.value=INVALID_HANDLE_VALUE;
#endif
}
#ifdef _WIN32
SaveStore::~SaveStore() { if(lock_) CloseHandle(lock_); }
#else
SaveStore::~SaveStore() {
    if(lockFile_>=0) { std::error_code ignored; std::filesystem::remove(lockPath_,ignored); close(lockFile_); }
}
#endif
void SaveStore::read(std::uint32_t offset,std::span<std::uint8_t> destination) const {
    checkRange(offset,destination.size());
    std::copy_n(bytes_.begin()+offset,destination.size(),destination.begin());
}
void SaveStore::write(std::uint32_t offset,std::span<const std::uint8_t> source) {
    checkRange(offset,source.size());
    if(source.empty()) return;
    auto candidate=bytes_;
    std::copy(source.begin(),source.end(),candidate.begin()+offset);
    static std::atomic<unsigned> sequence=0;
    auto temporary=path_;
#ifndef _WIN32
    const auto ticks=std::chrono::steady_clock::now().time_since_epoch()/std::chrono::milliseconds(1);
    temporary += ".pending-"+std::to_string(getpid())+"-"+std::to_string(ticks)+"-"+std::to_string(sequence++);
    bool owned=false;
    try {
        {
            Descriptor file{open(temporary.c_str(),O_WRONLY|O_CREAT|O_EXCL|O_CLOEXEC,0644)};
            if(file.value<0) throw std::runtime_error("Cannot create save transaction");
            owned=true;
            std::size_t written=0;
            while(written<candidate.size()) {
                const auto count=::write(file.value,candidate.data()+written,candidate.size()-written);
                if(count<=0) throw std::runtime_error("Cannot flush save transaction");
                written+=std::size_t(count);
            }
            if(fsync(file.value)!=0) throw std::runtime_error("Cannot flush save transaction");
        }
        if(readImage(temporary)!=candidate) throw std::runtime_error("Save readback verification failed");
        if(std::rename(temporary.c_str(),path_.c_str())!=0) throw std::runtime_error("Cannot publish save transaction");
        // The new name itself reaches the disk.
        if(Descriptor directory{open(path_.parent_path().c_str(),O_RDONLY|O_DIRECTORY|O_CLOEXEC)}; directory.value>=0) fsync(directory.value);
        bytes_=candidate;
    } catch(...) {
        if(owned) { std::error_code ignored; std::filesystem::remove(temporary,ignored); }
        throw;
    }
#else
    temporary += L".pending-"+std::to_wstring(GetCurrentProcessId())+L"-"+std::to_wstring(GetTickCount64())+L"-"+std::to_wstring(sequence++);
    bool owned=false;
    try {
        {
            Handle file{CreateFileW(temporary.c_str(),GENERIC_WRITE,0,nullptr,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,nullptr)};
            if(file.value==INVALID_HANDLE_VALUE) throw std::runtime_error("Cannot create save transaction");
            owned=true;
            DWORD written=0;
            if(!WriteFile(file.value,candidate.data(),static_cast<DWORD>(candidate.size()),&written,nullptr) || written!=candidate.size() || !FlushFileBuffers(file.value))
                throw std::runtime_error("Cannot flush save transaction");
        }
        if(readImage(temporary)!=candidate) throw std::runtime_error("Save readback verification failed");
        if(!MoveFileExW(temporary.c_str(),path_.c_str(),MOVEFILE_REPLACE_EXISTING|MOVEFILE_WRITE_THROUGH))
            throw std::runtime_error("Cannot publish save transaction");
        bytes_=candidate;
    } catch(...) {
        if(owned) { std::error_code ignored; std::filesystem::remove(temporary,ignored); }
        throw;
    }
#endif
}
}
