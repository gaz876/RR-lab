#!/bin/sh
# Pure delay policy: sender exit status and previous delay in seconds.
rr_delay() {
    case "$1" in
        0) printf '60\n';;
        2|5) printf '900\n';;
        *)
            case "$2" in
                60) printf '120\n';;
                120) printf '240\n';;
                240) printf '480\n';;
                *) printf '900\n';;
            esac
            ;;
    esac
}
