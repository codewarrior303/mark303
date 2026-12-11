#!/bin/sh
set -eu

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
        printf '\r\033[38;5;179m  %s  %s\033[0m' "$spinner_frame" "$spinner_label"
        spinner_index=$((spinner_index + 1))
        sleep 0.1
    done

    if wait "$spinner_pid"; then
        printf '\r\033[38;5;114m  ✓  %s complete.\033[0m\n' "$spinner_label"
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
    uv_bin=
    if command -v uv >/dev/null 2>&1; then
        uv_bin=$(command -v uv)
    elif [ -x "$HOME/.local/bin/uv" ]; then
        uv_bin="$HOME/.local/bin/uv"
    fi

    tool_bin="$HOME/.local/bin"
    if [ -n "$uv_bin" ]; then
        tool_bin=$("$uv_bin" tool dir --bin 2>/dev/null || printf '%s' "$tool_bin")
        installed_tools=$("$uv_bin" tool list 2>/dev/null | awk '/^[^ -][^ ]* v/ {print $1}')
        for package_name in mark303 markitdown; do
            case " $installed_tools " in
                *" $package_name "*)
                    if ! run_with_spinner "Removing $package_name CLI and dependencies" "$uv_bin" tool uninstall "$package_name"; then
                        exit 1
                    fi
                    ;;
            esac
        done
    fi

    printf '\033[38;5;179m  [1/2] Clearing command shortcuts...\033[0m\n'
    for alias in md Md MD; do
        if [ -L "$tool_bin/$alias" ] && { [ "$(readlink "$tool_bin/$alias")" = "mark303" ] || [ "$(readlink "$tool_bin/$alias")" = "markitdown" ]; }; then
            rm -f "$tool_bin/$alias"
        fi
    done

    printf '\033[38;5;179m  [2/2] Cleaning shell startup settings...\033[0m\n'
    for profile_file in "$HOME/.bashrc" "$HOME/.bash_profile" "$HOME/.bash_login" "$HOME/.profile" "$HOME/.zshrc" "$HOME/.config/fish/config.fish"; do
        [ -f "$profile_file" ] || continue
        sed '/# >>> MarkItDown CLI aliases >>>/,/# <<< MarkItDown CLI aliases <<</d; /# >>> Mark303 CLI aliases >>>/,/# <<< Mark303 CLI aliases <<</d' "$profile_file" > "$profile_file.tmp"
        cat "$profile_file.tmp" > "$profile_file"
        rm -f "$profile_file.tmp"
    done

    printf '\n\033[38;5;114m  ┌──────────────────────────────────────────────┐\033[0m\n'
    printf '\033[38;5;114m  │  ✓  Mark303 has been uninstalled             │\033[0m\n'
    printf '\033[38;5;114m  │     CLI, shortcuts, and shell setup removed.  │\033[0m\n'
    printf '\033[38;5;114m  └──────────────────────────────────────────────┘\033[0m\n'
    printf '     Restart your terminal to refresh its commands.\n\n'
    exit 0
fi

printf '  [1/5] Preparing the Python runtime...\n'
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

printf '  [2/5] Resolving and downloading Mark303...\n'
printf '  [3/5] Installing Mark303 and dependencies...\n'
run_with_spinner "Installing Mark303 and dependencies" "$uv_bin" tool install --upgrade --from 'git+https://github.com/codewarrior303/mark303.git#subdirectory=mark303' mark303
"$uv_bin" tool uninstall markitdown >/dev/null 2>&1 || true
printf '  [4/5] Setting up md, Md, and MD commands...\n'
"$uv_bin" tool update-shell >/dev/null 2>&1

tool_bin=$("$uv_bin" tool dir --bin)
if [ ! -x "$tool_bin/mark303" ]; then
    echo "Mark303 command executable was not installed at $tool_bin/mark303" >&2
    exit 1
fi

case_probe=".mark303-case-probe-$$"
upper_probe=$(printf '%s' "$case_probe" | tr '[:lower:]' '[:upper:]')
: > "$tool_bin/$case_probe"
case_insensitive=false
if [ -e "$tool_bin/$upper_probe" ]; then
    case_insensitive=true
fi
rm -f "$tool_bin/$case_probe"

if [ "$case_insensitive" = true ]; then
    ln -sfn mark303 "$tool_bin/md"
else
    for alias in md Md MD; do
        ln -sfn mark303 "$tool_bin/$alias"
    done
fi

write_posix_aliases() {
    profile_file=$1
    mkdir -p "$(dirname "$profile_file")"
    if [ -f "$profile_file" ]; then
        sed '/# >>> MarkItDown CLI aliases >>>/,/# <<< MarkItDown CLI aliases <<</d' "$profile_file" > "$profile_file.tmp"
        cat "$profile_file.tmp" > "$profile_file"
        rm -f "$profile_file.tmp"
    fi
    if [ -f "$profile_file" ] && grep -Fq '# >>> Mark303 CLI aliases >>>' "$profile_file"; then
        return
    fi

    cat >> "$profile_file" <<'EOF'
# >>> Mark303 CLI aliases >>>
for name in md Md MD; do
    unalias "$name" 2>/dev/null || true
done
alias md='mark303'
alias Md='mark303'
alias MD='mark303'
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
            sed '/# >>> MarkItDown CLI aliases >>>/,/# <<< MarkItDown CLI aliases <<</d' "$fish_config" > "$fish_config.tmp"
            cat "$fish_config.tmp" > "$fish_config"
            rm -f "$fish_config.tmp"
        fi
        if [ ! -f "$fish_config" ] || ! grep -Fq '# >>> Mark303 CLI aliases >>>' "$fish_config"; then
            cat >> "$fish_config" <<'EOF'
# >>> Mark303 CLI aliases >>>
function md; command mark303 $argv; end
function Md; command mark303 $argv; end
function MD; command mark303 $argv; end
# <<< Mark303 CLI aliases <<<
EOF
        fi
        ;;
    *)
        write_posix_aliases "$HOME/.profile"
        ;;
esac

printf '  [5/5] Preparing Documents/Mark303 output folder...\n'
mkdir -p "$HOME/Documents/Mark303"

printf '\n  +------------------------------------------------+\n'
printf '  |  MARK303 INSTALLED SUCCESSFULLY                |\n'
printf '  |  Your document converter is ready to use.      |\n'
printf '  +------------------------------------------------+\n'
printf '  Open a new terminal, then type md to begin.\n'
printf '  MD and Md work too.\n\n'
