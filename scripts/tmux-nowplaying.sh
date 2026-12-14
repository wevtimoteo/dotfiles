#!/usr/bin/env bash
# Now playing (Spotify) for the tmux status bar on macOS.
MAX_LEN=40

if ! spotify_pid=$(/usr/bin/pgrep -nx -u "$UID" Spotify); then
  printf '%s' '-'
  exit 0
fi

# Send read-only Apple Events to the existing PID to avoid opening Spotify
# every time the tmux status bar refreshes.
text=$(/usr/bin/osascript -l JavaScript - "$spotify_pid" 2>/dev/null <<'JXA'
ObjC.import("Foundation");
const descriptor = $.NSAppleEventDescriptor;
const waitReplyWithoutInteraction = 0x03 | 0x10;

function fourCharCode(value) {
    return Array.from(value).reduce((number, character) => (number << 8) + character.charCodeAt(0), 0);
}
function property(name, container = descriptor.nullDescriptor) {
    const record = descriptor.recordDescriptor;
    record.setDescriptorForKeyword(descriptor.descriptorWithTypeCode(fourCharCode("prop")), fourCharCode("want"));
    record.setDescriptorForKeyword(descriptor.descriptorWithEnumCode(fourCharCode("prop")), fourCharCode("form"));
    record.setDescriptorForKeyword(descriptor.descriptorWithTypeCode(fourCharCode(name)), fourCharCode("seld"));
    record.setDescriptorForKeyword(container, fourCharCode("from"));
    return record.coerceToDescriptorType(fourCharCode("obj "));
}
function get(target, specifier) {
    const event = descriptor.appleEventWithEventClassEventIDTargetDescriptorReturnIDTransactionID(
        fourCharCode("core"), fourCharCode("getd"), target, -1, 0);
    event.setParamDescriptorForKeyword(specifier, fourCharCode("----"));
    const error = Ref();
    const reply = event.sendEventWithOptionsTimeoutError(waitReplyWithoutInteraction, 2, error);
    if (reply.isNil()) throw new Error(ObjC.unwrap(error[0].localizedDescription));
    const failure = reply.paramDescriptorForKeyword(fourCharCode("errn"));
    if (!failure.isNil() && Number(failure.int32Value)) {
        throw new Error("Spotify get failed: " + Number(failure.int32Value));
    }
    return reply.paramDescriptorForKeyword(fourCharCode("----"));
}
function run([pid]) {
    const target = descriptor.descriptorWithProcessIdentifier(Number(pid));
    const state = Number(get(target, property("pPlS")).enumCodeValue);
    if (state !== fourCharCode("kPSP")) return "";

    const track = property("pTrk");
    const title = ObjC.unwrap(get(target, property("pnam", track)).stringValue);
    const artist = ObjC.unwrap(get(target, property("pArt", track)).stringValue);
    return title && artist ? artist + " - " + title : "";
}
JXA
)

if [ -z "$text" ]; then
  echo -n "-"
  exit 0
fi

if [ ${#text} -gt $MAX_LEN ]; then
  echo -n "${text:0:$MAX_LEN}…"
else
  echo -n "$text"
fi
