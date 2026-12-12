"""Central definition of the ETF universe used by the extraction and loading scripts.

Keeping the symbols in one module ensures every stage of the pipeline works from
the same 100-ETF universe instead of maintaining separate ticker lists."""

ETF_SYMBOLS = [
    "VOO", "QQQ", "VTI", "SPY", "IVV", "DIA", "IWM", "SCHB", "ITOT", "RSP",
    "VUG", "VTV", "IWF", "IWD", "SCHG", "SCHV", "VB", "VO", "IJR", "IJH",
    "VIG", "VYM", "SCHD", "DGRO", "HDV", "SDY", "DVY", "NOBL", "DGRW", "SPYD",
    "XLK", "VGT", "FTEC", "SMH", "SOXX", "XLV", "VHT", "XLF", "VFH", "XLY",
    "XLP", "XLE", "XLI", "XLC", "XLRE", "XLU", "XLB", "IYR", "VNQ", "REET",
    "ARKK", "BOTZ", "ROBO", "IGV", "SKYY", "CLOU", "HACK", "CIBR", "ICLN", "TAN",
    "EFA", "VEA", "IEFA", "VXUS", "IXUS", "VWO", "IEMG", "EEM", "EWJ", "EWZ",
    "INDA", "MCHI", "VGK", "EZU", "ACWI", "VT", "SCHF", "SCHE", "VSS", "DFAI",
    "BND", "AGG", "BNDX", "TLT", "IEF", "SHY", "SGOV", "TIP", "LQD", "HYG",
    "JNK", "MUB", "EMB", "BIL", "VCIT", "VCSH", "GOVT", "FBND", "PFFD", "USHY"
]
