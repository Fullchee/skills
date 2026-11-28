#!/usr/bin/env bash
# Opens a new Zed agent thread that reads a handoff document, and copies the document's path.
#
# Usage:
#   open-zed.sh <DOC_PATH>
#
# Prints the absolute path on the first line, then:
#   OPENED=yes | no (<why>)      the zed://agent URL was opened (open on macOS, xdg-open on Linux)
#   COPIED=yes | no (<why>)      the path is on the clipboard (pbcopy, wl-copy, or xclip)
# A missing or failing opener or clipboard tool never stops the script.
# $HANDOFF_OS overrides `uname -s` (Darwin or Linux).
set -uo pipefail

# Named doc_path, never path: in zsh, path is tied to $PATH.

urlencode() {
    # Byte-wise, so multibyte characters encode as their UTF-8 bytes, as jq's @uri does.
    local LC_ALL=C s="$1" out="" c n i
    for ((i = 0; i < ${#s}; i++)); do
        c="${s:i:1}"
        case "${c}" in
            [a-zA-Z0-9.~_-]) out+="${c}" ;;
            *)
                printf -v n '%d' "'${c}"
                printf -v c '%%%02X' $((n & 255))
                out+="${c}"
                ;;
        esac
    done
    printf '%s' "${out}"
}

zed_url() {
    local prompt
    prompt="$(urlencode "Read $1 and continue the work it describes.")"
    printf 'zed://agent?prompt=%s' "${prompt}"
}

opener() {
    case "$1" in
        Darwin) echo open ;;
        Linux) echo xdg-open ;;
        *) ;; # nothing: attempt reports an unsupported OS
    esac
}

clipboard() {
    case "$1" in
        Darwin) echo pbcopy ;;
        Linux)
            if [[ -n "${WAYLAND_DISPLAY:-}" ]]; then
                echo wl-copy
            else
                echo xclip
            fi
            ;;
        *) ;; # nothing: attempt reports an unsupported OS
    esac
}

copy() {
    if [[ "$1" == xclip ]]; then
        printf '%s' "$2" | xclip -selection clipboard
    else
        printf '%s' "$2" | "$1"
    fi
}

# Runs "$@" as a status line: <key>=yes, or no with the reason.
attempt() {
    local key="$1" tool="$2"
    shift 2
    if [[ -z "${tool}" ]]; then
        echo "${key}=no (unsupported OS)"
    elif ! command -v "${tool}" >/dev/null 2>&1; then
        echo "${key}=no (${tool} not found)"
    elif "$@" >/dev/null 2>&1; then
        echo "${key}=yes"
    else
        echo "${key}=no (${tool} failed)"
    fi
}

main() {
    local doc_path="${1:?usage: open-zed.sh <DOC_PATH>}" os url open_cmd copy_tool
    [[ "${doc_path}" == /* ]] || doc_path="${PWD}/${doc_path}"
    os="${HANDOFF_OS:-$(uname -s 2>/dev/null)}"
    url="$(zed_url "${doc_path}")"
    open_cmd="$(opener "${os}")"
    copy_tool="$(clipboard "${os}")"

    echo "${doc_path}"
    attempt OPENED "${open_cmd}" "${open_cmd}" "${url}"
    attempt COPIED "${copy_tool}" copy "${copy_tool}" "${doc_path}"
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
    main "$@"
fi
