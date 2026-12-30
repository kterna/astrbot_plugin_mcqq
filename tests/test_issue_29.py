"""Issue #29: native hover text must not contain nullable style fields.

The existing conftest installs types.ModuleType/sys.modules AstrBot doubles.
These modules import only astrbot.logger, already supplied by that fixture;
no plugin entry point, real server, socket or optional third-party library runs.
MessageSender and MessageBuilder are real; only WebSocket transport is replaced.
"""

import asyncio
import copy
import json
import sys
from pathlib import Path
from types import ModuleType

# For hyphenated directory paths pytest imports the root package as __init__.
# Isolate that unrelated runtime entrypoint; the business modules below are real.
_root = Path(__file__).resolve().parents[1]
if not _root.name.isidentifier() and "__init__" not in sys.modules:
    _package = ModuleType("__init__")
    _package.__file__ = str(_root / "__init__.py")
    _package.__path__ = [str(_root)]
    sys.modules["__init__"] = _package

from core.managers.message_sender import MessageSender
from core.utils.message_builder import MessageBuilder


def test_rich_sender_removes_null_hover_styles_before_transport():
    sent = []

    class Transport:
        async def send_message(self, payload):
            sent.append(json.loads(json.dumps(payload)))
            return True

    sender = MessageSender(Transport())
    assert asyncio.run(sender.send_rich_message("hello", "", "QQ user", [])) is True
    assert sent == [{
        "api": "broadcast",
        "data": {"message": [{
            "text": "hello", "color": "#E6E6FA", "bold": False,
            "italic": False, "underlined": False, "strikethrough": False,
            "obfuscated": False,
            "hoverEvent": {
                "action": "show_text",
                "contents": {
                    "text": "QQ user", "color": "gold", "bold": True,
                    "italic": False, "underlined": True,
                    "strikethrough": False, "obfuscated": False,
                },
            },
        }]},
    }]
    assert '"insertion": null' not in json.dumps(sent)
    assert '"font": null' not in json.dumps(sent)


def test_nested_hover_lists_preserve_values_and_do_not_mutate_input():
    component = {
        "text": "", "bold": False, "font": None,
        "hover_event": {"action": "SHOW_TEXT", "text": [
            {"text": "first", "insertion": None, "extra": [
                {"text": "child", "font": None, "bold": False},
            ]},
            {"text": "second", "font": None, "insertion": "kept"},
        ]},
    }
    original = copy.deepcopy(component)
    native = MessageBuilder.create_broadcast_message([component], wrap_components=False)
    assert native == {
        "api": "broadcast", "data": {"message": [{
            "text": "", "bold": False,
            "hoverEvent": {"action": "show_text", "contents": {
                "text": "", "extra": [
                    {"text": "first", "extra": [{"text": "child", "bold": False}]},
                    {"text": "second", "insertion": "kept"},
                ],
            }},
        }]},
    }
    assert component == original
    # The wrapped protocol's envelope and shallow-cleaning behavior stay intact.
    wrapped = MessageBuilder.create_broadcast_message([component], wrap_components=True)
    assert wrapped == {"api": "broadcast", "data": {"message": [{
        "type": "text", "data": {key: value for key, value in original.items()
                                   if value is not None},
    }]}}
