echo === Stage 3 Files ===
for %F in (
    src\artist\main.py
    src\artist\ui\main_window.py
    src\artist\ui\pages\converter_page.py
    src\artist\ui\pages\parameters_page.py
    src\artist\ui\widgets\toast.py
    src\artist\ui\widgets\event_stream.py
    src\artist\ui\style\dark.qss
    resources\theme\dark.qss
) do @if exist "%F" (for %A in ("%F") do @echo %~zA bytes  -  %F) else (echo MISSING  -  %F)