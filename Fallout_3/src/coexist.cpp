#include "coexist.hpp"

#include "ini.hpp"

#include <windows.h>
#include <cstring>
#include <cwctype>

namespace coexist
{
    namespace
    {
        bool exists(const std::wstring& path)
        {
            return GetFileAttributesW(path.c_str()) != INVALID_FILE_ATTRIBUTES;
        }

        std::wstring lower(std::wstring s)
        {
            for (auto& c : s)
                c = static_cast<wchar_t>(std::towlower(c));
            return s;
        }

        // "tick" in a file name, but not the one in "joystick"
        bool names_tick(const std::wstring& file)
        {
            const std::wstring name = lower(file);
            for (auto at = name.find(L"tick"); at != std::wstring::npos; at = name.find(L"tick", at + 1))
                if (at == 0 || name[at - 1] != L's')
                    return true;
            return false;
        }

        // The value of the first "key = N" line in a text file, whatever
        // section it sits in. Neither Stewie's ini nor Stutter Remover's
        // brace format can be trusted to a section name, so this looks at
        // lines only and skips ; comments. Case is ignored, as Windows does
        // for ini keys. -1 when the file or key is missing.
        int line_value(const std::wstring& path, const char* key)
        {
            HANDLE f = CreateFileW(path.c_str(), GENERIC_READ, FILE_SHARE_READ, nullptr, OPEN_EXISTING, 0, nullptr);
            if (f == INVALID_HANDLE_VALUE)
                return -1;
            std::string text;
            char buffer[8192];
            DWORD got = 0;
            while (ReadFile(f, buffer, sizeof(buffer), &got, nullptr) && got)
                text.append(buffer, got);
            CloseHandle(f);

            const std::string name = key;
            std::size_t start = 0;
            while (start < text.size())
            {
                std::size_t end = text.find('\n', start);
                if (end == std::string::npos)
                    end = text.size();
                std::string line = text.substr(start, end - start);
                start = end + 1;
                const auto first = line.find_first_not_of(" \t");
                if (first == std::string::npos || line[first] == ';' || _strnicmp(line.c_str() + first, name.c_str(), name.size()) != 0)
                    continue;
                const auto eq = line.find('=', first + name.size());
                if (eq == std::string::npos || line.find_first_not_of(" \t", first + name.size()) != eq)
                    continue;
                const auto digit = line.find_first_not_of(" \t", eq + 1);
                if (digit == std::string::npos)
                    return -1;
                return line[digit] >= '0' && line[digit] <= '9' ? line[digit] - '0' : -1;
            }
            return -1;
        }
    }

    Others scan(const std::wstring& plugins)
    {
        Others o;

        // lStewieAl's Tweaks keeps its ini in the plugins folder; some
        // installs put it in a Tweaks subfolder
        for (const wchar_t* name : {L"stewie_tweaks.ini", L"Tweaks\\stewie_tweaks.ini"})
            if (line_value(plugins + name, "bTickFix") == 1)
                o.stewie_tick_fix = true;

        if (exists(plugins + L"sr_Fallout_Stutter_Remover.dll"))
        {
            o.stutter_remover = true;
            // On by default, including when its ini has not been written yet
            o.stutter_remover_ticks = line_value(plugins + L"sr_Fallout_Stutter_Remover.ini", "bReplaceGetTickCount") != 0;
        }

        WIN32_FIND_DATAW found;
        HANDLE search = FindFirstFileW((plugins + L"*.dll").c_str(), &found);
        if (search != INVALID_HANDLE_VALUE)
        {
            do
            {
                if (names_tick(found.cFileName))
                    o.tick_plugin = narrow(found.cFileName);
            } while (FindNextFileW(search, &found));
            FindClose(search);
        }
        return o;
    }

    bool tick_taken(const Others& o)
    {
        return o.stewie_tick_fix || o.stutter_remover_ticks || !o.tick_plugin.empty();
    }
}
