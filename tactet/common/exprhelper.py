# Copyright (c) 2025-present Tactet, Inc.
# All rights reserved. Proprietary software.
# Running or operating this software requires valid, ongoing authorization from Tactet.
# See the LICENSE.md file and https://tactet.com/legal/license.html.

class ExprHelper:
    @classmethod
    def get_expr(cls, val: str) -> str | None:
        if val.startswith("{") and val.endswith("}"):
            return val[1:-1].strip()
        else:
            return None

