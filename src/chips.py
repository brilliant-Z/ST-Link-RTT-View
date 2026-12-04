# -*- coding: utf-8 -*-
"""
芯片表：OpenOCD target 脚本 + RTT 控制块可能所在的 RAM 区域。

ram 里每项是 (起始地址, 大小, 区域名)，扫描时按顺序试，命中即停。
片内 RAM 放前面，外部 SDRAM 放最后（慢）。

三极客智嵌社 TriGeek · brilliant
"""

CHIPS = [
    dict(name="STM32C0", target="stm32c0x.cfg", ram=[
        (0x20000000, 0x00004000, "SRAM"),
    ]),
    dict(name="STM32F0", target="stm32f0x.cfg", ram=[
        (0x20000000, 0x00008000, "SRAM"),
    ]),
    dict(name="STM32F1", target="stm32f1x.cfg", ram=[
        (0x20000000, 0x00018000, "SRAM"),
    ]),
    dict(name="STM32F2", target="stm32f2x.cfg", ram=[
        (0x20000000, 0x00020000, "SRAM"),
    ]),
    dict(name="STM32F3", target="stm32f3x.cfg", ram=[
        (0x20000000, 0x00010000, "SRAM"),
        (0x10000000, 0x00002000, "CCM"),
    ]),
    dict(name="STM32F4", target="stm32f4x.cfg", ram=[
        (0x20000000, 0x00020000, "SRAM"),
        (0x10000000, 0x00010000, "CCM"),
    ]),
    dict(name="STM32F7", target="stm32f7x.cfg", ram=[
        (0x20000000, 0x00080000, "DTCM+SRAM1"),
    ]),
    dict(name="STM32G0", target="stm32g0x.cfg", ram=[
        (0x20000000, 0x00024000, "SRAM"),
    ]),
    dict(name="STM32G4", target="stm32g4x.cfg", ram=[
        (0x20000000, 0x00020000, "SRAM"),
        (0x10000000, 0x00008000, "CCM"),
    ]),
    dict(name="STM32H7", target="stm32h7x.cfg", ram=[
        (0x24000000, 0x00080000, "AXI SRAM"),
        (0x20000000, 0x00020000, "DTCM"),
        (0x30000000, 0x00048000, "SRAM D2"),
        (0x38000000, 0x00010000, "SRAM4"),
        (0xD0800000, 0x00200000, "SDRAM Bank2"),
    ]),
    dict(name="STM32L0", target="stm32l0.cfg", ram=[
        (0x20000000, 0x00005000, "SRAM"),
    ]),
    dict(name="STM32L1", target="stm32l1.cfg", ram=[
        (0x20000000, 0x00014000, "SRAM"),
    ]),
    dict(name="STM32L4", target="stm32l4x.cfg", ram=[
        (0x20000000, 0x00020000, "SRAM"),
    ]),
    dict(name="STM32L5", target="stm32l5x.cfg", ram=[
        (0x20000000, 0x00040000, "SRAM"),
    ]),
    dict(name="STM32U0", target="stm32u0x.cfg", ram=[
        (0x20000000, 0x0000A000, "SRAM"),
    ]),
    dict(name="STM32U5", target="stm32u5x.cfg", ram=[
        (0x20000000, 0x000C0000, "SRAM"),
    ]),
    dict(name="STM32WB", target="stm32wbx.cfg", ram=[
        (0x20000000, 0x00040000, "SRAM"),
    ]),
    dict(name="STM32WL", target="stm32wlx.cfg", ram=[
        (0x20000000, 0x00010000, "SRAM"),
    ]),
]

SPEEDS = ["4000", "8000", "2000", "1000"]

DEFAULT_CHIP = "STM32H7"


def get_chip(name):
    for c in CHIPS:
        if c["name"] == name:
            return c
    return CHIPS[0]
