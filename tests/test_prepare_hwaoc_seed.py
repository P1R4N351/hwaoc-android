#!/usr/bin/env python3
"""Tests for games/totk/scripts/prepare_hwaoc_seed.py (positive and negative controls)."""
import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'games/totk/scripts'))
import prepare_hwaoc_seed as hwaoc_seed   # noqa: E402
import prepare_shader_seed as pss   # noqa: E402


def _make_nvn_shader(stage_num, salt, with_gfx_magic=True):
    ctl = bytearray(0x880)
    ctl[0:4] = hwaoc_seed.CTL_MAGIC
    struct.pack_into('<I', ctl, 0x20, 0x880)
    code_len = 0x100
    struct.pack_into('<II', ctl, 0x700, 0x80, code_len)
    struct.pack_into('<I', ctl, 0x714, stage_num)
    if stage_num == 5:
        struct.pack_into('<III', ctl, 0x748, 8, 1, 1)
    code = bytearray(code_len)
    if stage_num in (0, 1) and with_gfx_magic:
        code[0:4] = hwaoc_seed.GFX_MAGIC
    elif stage_num == 5:
        code[0:4] = b'\xf0\x07\x40\xe2'
    code[0x30:0x34] = struct.pack('<I', salt)
    return bytes(ctl), bytes(code)


def _wrap_idrk_chunked(payload, tid=0x7bcd279f):
    c = zlib.compress(payload)
    chunked = struct.pack('<I', len(c)) + c + struct.pack('<I', 0)
    hdr_sz = 0x38
    esz = hdr_sz + len(chunked)
    hdr = bytearray(hdr_sz)
    hdr[0:8] = b'IDRK0000'
    struct.pack_into('<QQQ', hdr, 8, esz, len(chunked), len(payload))
    struct.pack_into('<II', hdr, 0x28, tid, 0x100000)
    return bytes(hdr) + chunked


def _write_runtime_index(folder, files):
    strings, rows = bytearray(), bytearray()
    for rel, off, sz in files:
        enc = rel.encode('utf-8') + b'\0'
        rows.extend(struct.pack('<QQII', off, sz, len(strings), len(enc)))
        strings.extend(enc)
    hdr = struct.pack('<8sQQ', b'TOTKRFS1', len(files), 24 + len(rows))
    (folder / 'runtime-index.bin').write_bytes(hdr + rows + strings)


def _write_mock_translator(path, mismatch_stage=False, log_path=None, full_spirv=False):
    script = fr"""#!{sys.executable}
import json, pathlib, struct, sys

argv = sys.argv[1:]
out = pathlib.Path(argv[argv.index('--out') + 1])
mismatch = {mismatch_stage!r}
log_path = {str(log_path) if log_path else None!r}
full_spirv = {full_spirv!r}
models = {{'vs': 0, 'ps': 4, 'cs': 5}}
nums = {{'vs': 0, 'ps': 1, 'cs': 5}}

for line in sys.stdin:
    if not line.strip():
        continue
    req = json.loads(line)
    var = req['variant']
    stg = req['stage']
    assert pathlib.Path(req['code']).is_file()
    assert req.get('depth_minus_w') is False
    if log_path:
        with open(log_path, 'a') as lf:
            lf.write(f'{{var}}\n')
    em = 4 if (mismatch and stg == 'vs') else models[stg]
    local_line = 'local 8 1 1\n' if (full_spirv and stg == 'cs') else ''
    if full_spirv and not mismatch:
        words = [
            0x07230203, 0x00010500, 0, 5, 0,
            (2 << 16) | 17, 1,
            (3 << 16) | 14, 0, 1,
            (5 << 16) | 15, em, 1, 0x6e69616d, 0,
        ]
        if stg == 'ps':
            words += [(3 << 16) | 16, 1, 7]
        elif stg == 'cs':
            words += [(6 << 16) | 16, 1, 17, 8, 1, 1]
        words += [
            (2 << 16) | 19, 2,
            (3 << 16) | 33, 3, 2,
            (5 << 16) | 54, 2, 1, 0, 3,
            (2 << 16) | 248, 4,
            (1 << 16) | 253,
            (1 << 16) | 56,
        ]
    else:
        words = [0x07230203, 0x00010000, 0, 2, 0, (5 << 16) | 15, em, 1, 0x6e69616d, 0]
    (out / f'{{var}}.spv').write_bytes(struct.pack(f'<{{len(words)}}I', *words))
    (out / f'{{var}}.vk').write_text(f'vk 1\nstage {{nums[stg]}}\n{{local_line}}depth_minus_w {{int(req["depth_minus_w"])}}\n')
    flat = ';'.join(f'{{k}}:{{s}}={{v if isinstance(v, str) else v["type"]}}'
                    for k in ('attr', 'fout', 'img', 'tex')
                    for s, v in sorted(req.get(k, {{}}).items()))
    key = var.split('-')[0]
    vv = out / f'{{key}}.vv'
    prev = vv.read_text() if vv.is_file() else ''
    vv.write_text(prev + f'{{var}}\t{{flat}}\n')
    sys.stdout.write(json.dumps({{'ok': True}}) + '\n')
    sys.stdout.flush()
"""
    path.write_text(script)
    path.chmod(0o755)


class TestPrepareHwaocSeed(unittest.TestCase):
    def test_romfs_runtime_index_and_modules_pack(self):
        vs_ctl, vs_code = _make_nvn_shader(0, 1)
        ps_ctl, ps_code = _make_nvn_shader(1, 2)
        cs_ctl, cs_code = _make_nvn_shader(5, 3)
        mod_ctl, mod_code = _make_nvn_shader(0, 4)

        s2g = b'_S2G3000' + b'\0' * 0x20 + vs_ctl + vs_code + ps_ctl + ps_code + cs_ctl + cs_code
        idrk = _wrap_idrk_chunked(s2g)

        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            romfs = t / 'romfs'
            romfs.mkdir()
            romfs_bin = b'PAD!' + idrk
            (romfs / 'romfs.bin').write_bytes(romfs_bin)
            _write_runtime_index(romfs, [('asset/system.rdb.bin', 4, len(idrk))])
            cfg = t / 'romfs-config.txt'
            rsha = hashlib.sha256(romfs_bin).hexdigest()
            cfg.write_text(f'ROMFS_IMAGE_SIZE {len(romfs_bin)}\nROMFS_IMAGE_SHA256 {rsha}\n')

            mods = t / 'modules'
            mods.mkdir()
            (mods / 'main.patched.bin').write_bytes(b'\0' * 0x100 + mod_ctl + mod_code)

            xlate = t / 'mock_xlate'
            _write_mock_translator(xlate)
            slist = t / 'shader_list.tsv'
            slist.write_text('# empty\n')
            out = t / 'seed'

            report = hwaoc_seed.prepare(
                romfs, out, xlate, shader_list=slist, modules=mods, romfs_config=cfg
            )
            self.assertEqual(report['discovered'], 4)
            self.assertEqual(report['shaders'], 4)
            self.assertEqual(report['skipped'], [])
            pack = out / 'seed.vkpack'
            self.assertTrue(pack.is_file())
            self.assertEqual(pack.read_bytes()[:8], b'TOTKVKP1')
            sid = (out / 'seed-id.txt').read_text()
            self.assertEqual(sid, hashlib.sha256(pack.read_bytes()).hexdigest())
            self.assertEqual(len(sid), 64)
            scope = json.loads((out / 'shader-keys.json').read_text())
            self.assertEqual(scope['source_romfs_sha256'], rsha)
            self.assertEqual(len(scope['keys']), 4)
            vk_files = list(out.glob('*.vk'))
            self.assertEqual(len(vk_files), 4)
            self.assertTrue(all('depth_minus_w 0' in p.read_text() for p in vk_files))

    def test_romfs_tree_and_shader_list_variants(self):
        ps_ctl, ps_code = _make_nvn_shader(1, 99)
        ps_key = pss.digest(ps_ctl + ps_code)
        dok = b'_DOK0000' + b'\0' * 0x20 + ps_ctl + ps_code

        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            tree = t / 'tree'
            (tree / 'asset').mkdir(parents=True)
            # Raw uncompressed IDRK with tid=0x20a6a0bb
            hdr = bytearray(0x38)
            hdr[0:8] = b'IDRK0000'
            struct.pack_into('<QQQ', hdr, 8, 0x38 + len(dok), len(dok), len(dok))
            struct.pack_into('<II', hdr, 0x28, 0x20a6a0bb, 0)
            (tree / 'asset/system.rdb.bin').write_bytes(bytes(hdr) + dok)

            slist = t / 'shader_list.tsv'
            deps = '{"attr":{},"fout":{},"img":{},"tex":{"0":"2d_depth"}}'
            slist.write_text(f'V\t{ps_key}\t{deps}\n')
            xlate = t / 'mock_xlate'
            _write_mock_translator(xlate)
            out = t / 'seed'

            report = hwaoc_seed.prepare(tree, out, xlate, is_tree=True, shader_list=slist, pack=False)
            self.assertEqual(report['discovered'], 1)
            self.assertEqual(report['shaders'], 2)
            self.assertFalse((out / 'seed.vkpack').exists())
            self.assertEqual(len((out / f'{ps_key}.vv').read_text().splitlines()), 2)

    def test_negative_controls(self):
        # 1. VS without GFX_MAGIC must be rejected
        bad_vs_ctl, bad_vs_code = _make_nvn_shader(0, 7, with_gfx_magic=False)
        self.assertEqual(list(hwaoc_seed.ktgl_shaders(bad_vs_ctl + bad_vs_code)), [])

        # 2. Corrupt zlib chunk in IDRK raises
        hdr = bytearray(0x38)
        hdr[0:8] = b'IDRK0000'
        bad_chunk = struct.pack('<I', 8) + b'not-zlib' + struct.pack('<I', 0)
        struct.pack_into('<QQQ', hdr, 8, 0x38 + len(bad_chunk), len(bad_chunk), 100)
        struct.pack_into('<II', hdr, 0x28, 0x7bcd279f, 0x100000)
        with self.assertRaises((zlib.error, ValueError)):
            list(hwaoc_seed.iter_rdb_shaders(bytes(hdr) + bad_chunk))

        # 3. Corrupt runtime-index header raises ValueError
        with tempfile.TemporaryDirectory() as tmp:
            bad_idx = Path(tmp) / 'runtime-index.bin'
            bad_idx.write_bytes(b'BADMAGIC' + b'\0' * 32)
            with self.assertRaises(ValueError):
                hwaoc_seed.read_runtime_index(bad_idx)

        # 4. Stage-mismatched SPIR-V raises ValueError
        vs_ctl, vs_code = _make_nvn_shader(0, 55)
        idrk = _wrap_idrk_chunked(b'_S2G3000' + b'\0' * 0x20 + vs_ctl + vs_code)
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            romfs = t / 'romfs'
            romfs.mkdir()
            (romfs / 'romfs.bin').write_bytes(idrk)
            _write_runtime_index(romfs, [('asset/system.rdb.bin', 0, len(idrk))])
            xlate = t / 'mock_xlate'
            _write_mock_translator(xlate, mismatch_stage=True)
            with self.assertRaises(ValueError):
                hwaoc_seed.prepare(romfs, t / 'seed', xlate, shader_list=t / 'missing.tsv')


    def test_resume_and_jobs_skips_completed_partial_variants(self):
        vs_ctl, vs_code = _make_nvn_shader(0, 10)
        ps_ctl, ps_code = _make_nvn_shader(1, 20)
        vs_key = pss.digest(vs_ctl + vs_code)
        ps_key = pss.digest(ps_ctl + ps_code)
        ans_json = json.dumps(pss.ANSWERS, sort_keys=True, separators=(',', ':'))
        sfx = hashlib.sha256(ans_json.encode()).hexdigest()[:12]
        vs_var = f'{vs_key}-{sfx}'
        ps_var = f'{ps_key}-{sfx}'
        dok = b'_DOK0000' + b'\0' * 0x20 + vs_ctl + vs_code + ps_ctl + ps_code

        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            tree = t / 'tree'
            (tree / 'asset').mkdir(parents=True)
            hdr = bytearray(0x38)
            hdr[0:8] = b'IDRK0000'
            struct.pack_into('<QQQ', hdr, 8, 0x38 + len(dok), len(dok), len(dok))
            struct.pack_into('<II', hdr, 0x28, 0x20a6a0bb, 0)
            (tree / 'asset/system.rdb.bin').write_bytes(bytes(hdr) + dok)

            out = t / 'seed'
            partial = t / 'seed.partial'
            partial.mkdir()
            words = [0x07230203, 0x00010000, 0, 2, 0, (5 << 16) | 15, 0, 1, 0x6e69616d, 0]
            (partial / f'{vs_var}.spv').write_bytes(struct.pack(f'<{len(words)}I', *words))
            (partial / f'{vs_var}.vk').write_text('vk 1\nstage 0\ndepth_minus_w 0\n')
            (partial / f'{vs_key}.vv').write_text(f'{vs_var}\t\n')

            log = t / 'translated.log'
            xlate = t / 'mock_xlate'
            _write_mock_translator(xlate, log_path=log)
            slist = t / 'shader_list.tsv'
            slist.write_text('# empty\n')

            report = hwaoc_seed.prepare(tree, out, xlate, is_tree=True, shader_list=slist, jobs=2, resume=True)
            self.assertEqual(report['shaders'], 2)
            translated = log.read_text().splitlines()
            self.assertEqual(translated, [ps_var])
            self.assertTrue((out / 'seed.vkpack').is_file())

    def test_optimize_and_validate_with_real_spirv_tools(self):
        import shutil
        if not (shutil.which('spirv-opt') and shutil.which('spirv-val')):
            self.skipTest('needs spirv-opt and spirv-val')
        vs_ctl, vs_code = _make_nvn_shader(0, 31)
        cs_ctl, cs_code = _make_nvn_shader(5, 32)
        s2g = b'_S2G3000' + b'\0' * 0x20 + vs_ctl + vs_code + cs_ctl + cs_code
        idrk = _wrap_idrk_chunked(s2g)

        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            romfs = t / 'romfs'
            romfs.mkdir()
            (romfs / 'romfs.bin').write_bytes(idrk)
            _write_runtime_index(romfs, [('asset/system.rdb.bin', 0, len(idrk))])
            xlate = t / 'mock_xlate'
            _write_mock_translator(xlate, full_spirv=True)
            slist = t / 'shader_list.tsv'
            slist.write_text('# empty\n')
            out = t / 'seed'

            report = hwaoc_seed.prepare(romfs, out, xlate, shader_list=slist, jobs=2, validate=True, optimize=True)
            self.assertTrue(report['optimized'])
            self.assertEqual(report['optimization']['validated'], 2)
            self.assertTrue((out / 'optimization.json').is_file())
            self.assertTrue((out / 'seed.vkpack').is_file())

    def test_jobs_and_validate_negative_controls(self):
        vs_ctl, vs_code = _make_nvn_shader(0, 41)
        idrk = _wrap_idrk_chunked(b'_S2G3000' + b'\0' * 0x20 + vs_ctl + vs_code)
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            romfs = t / 'romfs'
            romfs.mkdir()
            (romfs / 'romfs.bin').write_bytes(idrk)
            _write_runtime_index(romfs, [('asset/system.rdb.bin', 0, len(idrk))])
            xlate = t / 'mock_xlate'
            _write_mock_translator(xlate)
            slist = t / 'shader_list.tsv'
            slist.write_text('# empty\n')
            with self.assertRaisesRegex(ValueError, '--jobs'):
                hwaoc_seed.prepare(romfs, t / 'seed', xlate, shader_list=slist, jobs=0)
            bad_val = t / 'fail_val'
            bad_val.write_text('#!/bin/sh\nif [ "$1" = "--version" ]; then exit 0; fi\necho bad >&2; exit 1\n')
            bad_val.chmod(0o755)
            with self.assertRaises(ValueError):
                hwaoc_seed.prepare(romfs, t / 'seed_val', xlate, shader_list=slist, validate=True, spirv_val=str(bad_val))

    def test_unaligned_idrk_and_ktgl_shaders_are_extracted(self):
        c0, k0 = _make_nvn_shader(0, 101)
        c1, k1 = _make_nvn_shader(1, 102)
        c2, k2 = _make_nvn_shader(5, 103)
        c3, k3 = _make_nvn_shader(1, 104)
        # Entry 0 has odd esz so entry 1 starts at an unaligned offset, and each _S2G3000
        # payload places shaders at hit % 4 in (1, 2, 3), plus a decoy CTL_MAGIC 1 byte earlier.
        s2g_0 = (b'_S2G3000' + b'\x00' * 5 + hwaoc_seed.CTL_MAGIC[:1] + hwaoc_seed.CTL_MAGIC
                 + c0[4:] + k0 + b'\xaa' + c1 + k1 + b'\xbb' * 3)
        s2g_1 = b'_S2G3000' + b'\x00' * 3 + c2 + k2 + b'\xcc' * 2 + c3 + k3
        # Make uncompressed IDRK entries with odd first entry size (no 4-byte padding between entries).
        if len(s2g_0) % 4 == 0:
            s2g_0 += b'\x00'
        def raw_idrk(pay):
            hdr = bytearray(0x38)
            hdr[0:8] = b'IDRK0000'
            struct.pack_into('<QQQ', hdr, 8, 0x38 + len(pay), len(pay), len(pay))
            struct.pack_into('<II', hdr, 0x28, 0x7bcd279f, 0)
            return bytes(hdr) + pay
        rdb = raw_idrk(s2g_0) + raw_idrk(s2g_1)
        found = [(k, stg) for k, stg, _, _ in hwaoc_seed.iter_rdb_shaders(rdb)]
        expected = [
            (pss.digest(c0 + k0), 'vs'),
            (pss.digest(c1 + k1), 'ps'),
            (pss.digest(c2 + k2), 'cs'),
            (pss.digest(c3 + k3), 'ps'),
        ]
        self.assertEqual(found, expected)

    def test_optimize_exclude_key_omits_invalid_module(self):
        import shutil
        if not (shutil.which('spirv-opt') and shutil.which('spirv-val')):
            self.skipTest('needs spirv-opt and spirv-val')
        vs_ctl, vs_code = _make_nvn_shader(0, 51)
        cs_ctl, cs_code = _make_nvn_shader(5, 52)
        cs_key = pss.digest(cs_ctl + cs_code)
        s2g = b'_S2G3000' + b'\x00' * 0x20 + vs_ctl + vs_code + cs_ctl + cs_code
        idrk = _wrap_idrk_chunked(s2g)

        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            romfs = t / 'romfs'
            romfs.mkdir()
            (romfs / 'romfs.bin').write_bytes(idrk)
            _write_runtime_index(romfs, [('asset/system.rdb.bin', 0, len(idrk))])
            xlate = t / 'mock_xlate'
            _write_mock_translator(xlate, full_spirv=True)
            slist = t / 'shader_list.tsv'
            slist.write_text('# empty\n')
            out = t / 'seed'

            report = hwaoc_seed.prepare(
                romfs, out, xlate, shader_list=slist, jobs=2, optimize=True, exclude_keys=[cs_key],
            )
            self.assertEqual(report['shaders'], 1)
            self.assertEqual(report['optimization']['validated'], 1)
            self.assertEqual(report['optimization']['excluded_keys'], [cs_key])
            opt_meta = json.loads((out / 'optimization.json').read_text())
            self.assertEqual(opt_meta['excluded_keys'], [cs_key])
            self.assertFalse((out / f'{cs_key}.vv').exists())


if __name__ == '__main__':
    unittest.main()
