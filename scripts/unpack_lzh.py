"""Read exactly one expected LZH member via system libarchive (no extraction to disk)."""
import ctypes as C
import ctypes.util
import os


def unpack_lzh(path, member, limit=10_000_000):
    libname = ctypes.util.find_library('archive')
    if not libname:
        raise RuntimeError('system libarchive is required')
    lib = C.CDLL(libname)
    def bind(name, result, *args):
        fn = getattr(lib, name)
        fn.restype, fn.argtypes = result, list(args)
        return fn
    ptr = C.c_void_p
    new = bind('archive_read_new', ptr)
    support = bind('archive_read_support_format_lha', C.c_int, ptr)
    open_file = bind('archive_read_open_filename', C.c_int, ptr, C.c_char_p, C.c_size_t)
    next_header = bind('archive_read_next_header', C.c_int, ptr, C.POINTER(ptr))
    pathname = bind('archive_entry_pathname', C.c_char_p, ptr)
    filetype = bind('archive_entry_filetype', C.c_uint, ptr)
    read = bind('archive_read_data', C.c_ssize_t, ptr, ptr, C.c_size_t)
    free = bind('archive_read_free', C.c_int, ptr)
    archive = new()
    if not archive:
        raise RuntimeError('archive allocation failed')
    try:
        if support(archive) != 0 or open_file(archive, os.fsencode(path), 65536) != 0:
            raise ValueError('cannot open LZH archive')
        entry = ptr()
        if next_header(archive, C.byref(entry)) != 0:
            raise ValueError('missing archive member')
        name = pathname(entry)
        if not name or name.decode('ascii').upper() != member.upper() or filetype(entry) != 0o100000:
            raise ValueError('unexpected archive member')
        out = bytearray()
        buffer = C.create_string_buffer(65536)
        while True:
            n = read(archive, buffer, len(buffer))
            if n < 0:
                raise ValueError('archive read failed')
            if n == 0:
                break
            out.extend(buffer.raw[:n])
            if len(out) > limit:
                raise ValueError('oversized archive member')
        if not out or next_header(archive, C.byref(entry)) != 1:
            raise ValueError('empty or unexpected additional archive member')
        return bytes(out)
    finally:
        free(archive)
