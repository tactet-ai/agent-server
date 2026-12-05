# Copyright (c) 2025-present Tactet, Inc.
# All rights reserved. Proprietary software.
# Running or operating this software requires valid, ongoing authorization from Tactet.
# See the LICENSE.md file and https://tactet.com/legal/license.html.

from __future__ import annotations

import time


class Epoch:
    @classmethod
    def ms(cls) -> int:
        return time.time_ns() // 1_000_000

