#!/bin/bash
# Двоен клик = стартувај ја апликацијата „Оптимизација"
cd "$(dirname "$0")"

# Стопирај стар процес на истиот порт
OLD=$(lsof -ti:5002 2>/dev/null)
[ -n "$OLD" ] && kill -9 $OLD 2>/dev/null && sleep 1

# Истиот python што се користи во терминал. Порано тука се бараше
# venv од друг проект — таму ги немаше новите библиотеки.
if command -v python3 &>/dev/null; then
    PY="python3"
else
    PY="python"
fi

# Провери дека сè е инсталирано пред да се стартува
if ! $PY -c "import pulp, flask, flask_cors, pandas, numpy, openpyxl" 2>/dev/null; then
    echo "Фалат библиотеки. Инсталирај со:"
    echo "    pip install pulp flask flask-cors pandas numpy openpyxl"
    echo
    read -p "Притисни Enter за да затвориш."
    exit 1
fi

# Првото стартување чита PVGIS и ги гради облиците — трае подолго
(sleep 12 && open "http://127.0.0.1:5002/") &
$PY api.py
