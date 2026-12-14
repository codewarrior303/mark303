#!/bin/sh
set -eu

if [ -t 1 ] && [ -z "${NO_COLOR:-}" ] && [ "${TERM:-}" != "dumb" ]; then
    esc=$(printf '\033')
    accent="${esc}[38;2;228;196;119m"
    muted="${esc}[38;2;183;169;117m"
    success="${esc}[1;38;2;228;196;119m"
    reset="${esc}[0m"
else
    accent=''
    muted=''
    success=''
    reset=''
fi

show_brand() {
    brand='⟦M303⟧  M A R K 3 0 3'
    indent=$(( (49 - ${#brand}) / 2 ))
    printf '\n%s%*s%s%s\n' "$accent" "$indent" '' "$brand" "$reset"
    printf '%s  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━%s\n\n' "$accent" "$reset"
}

show_step() {
    printf '%s  ◆ %s%s  %s%s%s\n' "$accent" "$1" "$reset" "$muted" "$2" "$reset"
}

run_with_spinner() {
    spinner_label=$1
    shift
    spinner_log="${TMPDIR:-/tmp}/mark303-install-$$.log"
    spinner_status="${TMPDIR:-/tmp}/mark303-install-$$.status"

    if [ ! -t 1 ]; then
        if "$@" > "$spinner_log" 2>&1; then
            rm -f "$spinner_log"
            return 0
        else
            command_status=$?
            cat "$spinner_log" >&2
            rm -f "$spinner_log"
            return "$command_status"
        fi
    fi

    (
        if "$@" > "$spinner_log" 2>&1; then
            command_status=0
        else
            command_status=$?
        fi
        printf '%s' "$command_status" > "$spinner_status"
        exit "$command_status"
    ) &
    spinner_pid=$!
    spinner_frames='|/-\\'
    spinner_index=0
    printf '\033[?25l'
    while [ ! -f "$spinner_status" ]; do
        spinner_frame=$(printf '%s' "$spinner_frames" | cut -c $((spinner_index % 4 + 1)) )
        printf '\r%s  %s  %s%s' "$accent" "$spinner_frame" "$spinner_label" "$reset"
        spinner_index=$((spinner_index + 1))
        sleep 0.1
    done

    if wait "$spinner_pid"; then
        printf '\r\033[K'
        rm -f "$spinner_log" "$spinner_status"
    else
        command_status=$?
        printf '\r\033[38;5;203m  ✗  %s failed.\033[0m\n' "$spinner_label"
        cat "$spinner_log" >&2
        rm -f "$spinner_log" "$spinner_status"
        printf '\033[?25h'
        return "$command_status"
    fi
    printf '\033[?25h'
}

if [ "${1:-}" = "--uninstall" ]; then
    show_brand
    uv_bin=
    if command -v uv >/dev/null 2>&1; then
        uv_bin=$(command -v uv)
    elif [ -x "$HOME/.local/bin/uv" ]; then
        uv_bin="$HOME/.local/bin/uv"
    fi

    tool_bin="$HOME/.local/bin"
    if [ -n "$uv_bin" ]; then
        tool_bin=$("$uv_bin" tool dir --bin 2>/dev/null || printf '%s' "$tool_bin")
    fi

    show_step '01' 'Uninstall Mark303 and its app environment'
    if [ -n "$uv_bin" ]; then
        installed_tools=$("$uv_bin" tool list 2>/dev/null | awk '/^[^ -][^ ]* v/ {print $1}')
        for package_name in mark303 markitdown; do
            case " $installed_tools " in
                *" $package_name "*)
                    if ! run_with_spinner 'Uninstalling Mark303 and dependencies' "$uv_bin" tool uninstall "$package_name"; then
                        exit 1
                    fi
                    ;;
            esac
        done
    fi

    show_step '02' 'Remove the Mark303 command shortcuts'
    for alias in m303 md Md MD; do
        if [ -L "$tool_bin/$alias" ] && { [ "$(readlink "$tool_bin/$alias")" = "mark303" ] || [ "$(readlink "$tool_bin/$alias")" = "markitdown" ]; }; then
            rm -f "$tool_bin/$alias"
        fi
    done

    show_step '03' 'Clean Mark303 shell configuration'
    for profile_file in "$HOME/.bashrc" "$HOME/.bash_profile" "$HOME/.bash_login" "$HOME/.profile" "$HOME/.zshrc" "$HOME/.config/fish/config.fish"; do
        [ -f "$profile_file" ] || continue
        sed '/# >>> MarkItDown CLI aliases >>>/,/# <<< MarkItDown CLI aliases <<</d; /# >>> Mark303 CLI aliases >>>/,/# <<< Mark303 CLI aliases <<</d' "$profile_file" > "$profile_file.tmp"
        cat "$profile_file.tmp" > "$profile_file"
        rm -f "$profile_file.tmp"
    done

    printf '\n%s  ✓  Uninstalling Mark303 and dependencies%s\n' "$success" "$reset"
    printf '\n%s  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━%s\n' "$success" "$reset"
    status='MARK303 UNINSTALLED'
    indent=$(( (49 - ${#status}) / 2 ))
    printf '%s%*s%s%s\n' "$success" "$indent" '' "$status" "$reset"
    status='App and command setup removed.'
    indent=$(( (49 - ${#status}) / 2 ))
    printf '%s%*s%s%s\n' "$muted" "$indent" '' "$status" "$reset"
    printf '%s  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━%s\n' "$success" "$reset"
    printf '\n'
    exit 0
fi

show_brand
show_step '01' 'Prepare the Python runtime'
if command -v uv >/dev/null 2>&1; then
    uv_bin=$(command -v uv)
else
    if ! command -v curl >/dev/null 2>&1; then
        echo "curl is required to download the installer." >&2
        exit 1
    fi

    uv_install_dir=${UV_INSTALL_DIR:-"$HOME/.local/bin"}
    curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR="$uv_install_dir" sh
    uv_bin="$uv_install_dir/uv"
fi

show_step '02' 'Download and install Mark303'
run_with_spinner 'Installing Mark303 and dependencies' "$uv_bin" tool install --upgrade --from 'git+https://github.com/codewarrior303/mark303.git#subdirectory=mark303' mark303
"$uv_bin" tool uninstall markitdown >/dev/null 2>&1 || true
show_step '03' 'Configure the m303 command'
"$uv_bin" tool update-shell >/dev/null 2>&1

tool_bin=$("$uv_bin" tool dir --bin)
if [ ! -x "$tool_bin/m303" ]; then
    echo "Mark303 command executable was not installed at $tool_bin/m303" >&2
    exit 1
fi

write_posix_aliases() {
    profile_file=$1
    mkdir -p "$(dirname "$profile_file")"
    if [ -f "$profile_file" ]; then
        sed '/# >>> MarkItDown CLI aliases >>>/,/# <<< MarkItDown CLI aliases <<</d; /# >>> Mark303 CLI aliases >>>/,/# <<< Mark303 CLI aliases <<</d' "$profile_file" > "$profile_file.tmp"
        cat "$profile_file.tmp" > "$profile_file"
        rm -f "$profile_file.tmp"
    fi
    cat >> "$profile_file" <<'EOF'
# >>> Mark303 CLI aliases >>>
unalias m303 2>/dev/null || true
alias m303='command m303'
# <<< Mark303 CLI aliases <<<
EOF
}

shell_name=${SHELL##*/}
case "$shell_name" in
    bash)
        write_posix_aliases "$HOME/.bashrc"
        if [ -f "$HOME/.bash_profile" ]; then
            write_posix_aliases "$HOME/.bash_profile"
        elif [ -f "$HOME/.bash_login" ]; then
            write_posix_aliases "$HOME/.bash_login"
        else
            write_posix_aliases "$HOME/.profile"
        fi
        ;;
    zsh)
        write_posix_aliases "$HOME/.zshrc"
        ;;
    fish)
        fish_config="$HOME/.config/fish/config.fish"
        mkdir -p "$(dirname "$fish_config")"
        if [ -f "$fish_config" ]; then
            sed '/# >>> MarkItDown CLI aliases >>>/,/# <<< MarkItDown CLI aliases <<</d; /# >>> Mark303 CLI aliases >>>/,/# <<< Mark303 CLI aliases <<</d' "$fish_config" > "$fish_config.tmp"
            cat "$fish_config.tmp" > "$fish_config"
            rm -f "$fish_config.tmp"
        fi
        cat >> "$fish_config" <<'EOF'
# >>> Mark303 CLI aliases >>>
function m303; command m303 $argv; end
# <<< Mark303 CLI aliases <<<
EOF
        ;;
    *)
        write_posix_aliases "$HOME/.profile"
        ;;
esac

show_step '04' 'Create your Documents/Mark303 folders'
output_dir="$HOME/Documents/Mark303"
for folder in PDF Word Excel PowerPoint 'Plain text' HTML CSV JSON XML ZIP; do
    mkdir -p "$output_dir/$folder"
done

if ! command -v tesseract >/dev/null 2>&1; then
    show_step '05' 'Install Tesseract OCR for Bangla & multilingual PDFs'
    if command -v brew >/dev/null 2>&1; then
        brew install tesseract tesseract-lang >/dev/null 2>&1 || true
    elif command -v apt-get >/dev/null 2>&1; then
        if [ "$(id -u)" -eq 0 ]; then
            apt-get update -qq >/dev/null 2>&1 && apt-get install -y -qq tesseract-ocr tesseract-ocr-ben >/dev/null 2>&1 || true
        elif command -v sudo >/dev/null 2>&1 && sudo -n true 2>/dev/null; then
            sudo apt-get update -qq >/dev/null 2>&1 && sudo apt-get install -y -qq tesseract-ocr tesseract-ocr-ben >/dev/null 2>&1 || true
        fi
    elif command -v dnf >/dev/null 2>&1 && command -v sudo >/dev/null 2>&1 && sudo -n true 2>/dev/null; then
        sudo dnf install -y -q tesseract tesseract-langpack-ben >/dev/null 2>&1 || true
    elif command -v pacman >/dev/null 2>&1 && command -v sudo >/dev/null 2>&1 && sudo -n true 2>/dev/null; then
        sudo pacman -Sy --noconfirm tesseract tesseract-data-ben >/dev/null 2>&1 || true
    fi
fi

printf '%s  ✓  Installing Mark303 and dependencies%s\n' "$success" "$reset"
printf '\n%s  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━%s\n' "$success" "$reset"
status='MARK303 IS READY'
indent=$(( (49 - ${#status}) / 2 ))
printf '%s%*s%s%s\n' "$success" "$indent" '' "$status" "$reset"
status='Open a new terminal and run m303.'
indent=$(( (49 - ${#status}) / 2 ))
printf '%s%*s%s%s\n' "$muted" "$indent" '' "$status" "$reset"
printf '%s  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━%s\n\n' "$success" "$reset"
