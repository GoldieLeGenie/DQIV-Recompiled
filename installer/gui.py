"""The setup window: python -m installer.gui (Setup.bat on Windows, Setup.sh on Linux)

Asks for the European ROM, the optional Android .obb and the game folder, runs `python -m installer ...`
(backend.py) as a subprocess and shows its JSON events: each step, its progress, the log. The window text is in
installer/text/<fr|en>.json.

    --lang fr|en     window language (default: the system's)
"""
import argparse
import json
import locale
import os
import queue
import signal
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from tkinter import font as tkfont

from . import backend

TEXT = Path(__file__).resolve().parent / 'text'
LANGUAGES = ('fr', 'en')
POLL_MS = 80
PAD = 14
WIDTH = 640   # text wrap width
GLYPH = {'pending': '○', 'started': '▶', 'done': '✔', 'skipped': '–', 'failed': '✖'}
COLOR = {'pending': '#8a8a8a', 'started': '#1a5fb4', 'done': '#26a269', 'skipped': '#8a8a8a', 'failed': '#c01c28'}


def system_language():
    names = [os.environ.get(v, '') for v in ('LC_ALL', 'LC_MESSAGES', 'LANG', 'LANGUAGE')]
    if os.name == 'nt':
        try:
            import ctypes
            names.insert(0, locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), ''))
        except (AttributeError, OSError):
            pass
    for name in names:
        if name[:2].lower() in LANGUAGES:
            return name[:2].lower()
    return 'en'


class Catalog:
    def __init__(self, lang):
        self.english = json.loads((TEXT / 'en.json').read_text(encoding='utf-8'))
        self.set(lang)

    def set(self, lang):
        self.lang = lang if lang in LANGUAGES else 'en'
        self.text = json.loads((TEXT / (self.lang + '.json')).read_text(encoding='utf-8'))

    def __call__(self, id, **params):
        text = self.text.get(id) or self.english.get(id) or id
        if 'step' in params:
            params['step'] = self(str('step.' + params['step']))
        try:
            return text.format(**params)
        except (KeyError, IndexError, ValueError):
            return text


def backend_python():
    """The setup's Python with a console stream (pythonw.exe has none: its python.exe runs the setup)."""
    exe = Path(sys.executable)
    if exe.name.lower() == 'pythonw.exe' and (exe.parent / 'python.exe').is_file():
        return str(exe.parent / 'python.exe')
    return sys.executable


def default_dest(layout):
    return str(layout.root / 'dist')


class App:
    def __init__(self, root, lang, layout=None):
        self.root = root
        self.layout = layout or backend.Layout()
        self.cat = Catalog(lang)
        self.bound = []              # (widget, option, id) retranslated on a language change
        self.process = None
        self.events = queue.Queue()
        self.cancelled = False
        self.log_lines = []
        self.steps = {}
        self.step_state = {}
        self.result = None
        self.exe = None
        self.error = None
        self.warnings = []
        self.vars = {n: tk.StringVar() for n in ('rom', 'obb', 'dest')}
        self.vars['dest'].set(default_dest(self.layout))
        self.option = tk.BooleanVar(value=True)   # Linux: applications menu, Windows: desktop shortcut

        root.title(self.cat('ui.title'))
        root.protocol('WM_DELETE_WINDOW', self.on_close)
        families = set(tkfont.families(root))
        default = tkfont.nametofont('TkDefaultFont').actual('family')
        self.font = next((f for f in ('Segoe UI', 'Cantarell', 'Noto Sans', 'DejaVu Sans', 'Ubuntu') if f in families),
                         default)
        self.mono = next((f for f in ('Consolas', 'DejaVu Sans Mono', 'Noto Sans Mono') if f in families),
                         tkfont.nametofont('TkFixedFont').actual('family'))
        style = ttk.Style(root)
        if os.name != 'nt' and 'clam' in style.theme_names():
            style.theme_use('clam')
        style.configure('.', font=(self.font, 10))
        style.configure('Title.TLabel', font=(self.font, 16, 'bold'))
        style.configure('Subtitle.TLabel', foreground='#666666')
        style.configure('Heading.TLabel', font=(self.font, 12, 'bold'))
        style.configure('Notice.TLabel', background='#fff3cd', foreground='#664d03', padding=8)
        style.configure('Err.TLabel', foreground='#c01c28')
        style.configure('Ok.TLabel', foreground='#26a269')
        style.configure('Hint.TLabel', foreground='#666666')
        style.configure('Accent.TButton', font=(self.font, 10, 'bold'))
        self.icon = None
        if self.layout.icon.is_file():
            try:
                self.icon = tk.PhotoImage(file=str(self.layout.icon))
                root.iconphoto(True, self.icon)
                self.badge = self.icon.subsample(max(1, self.icon.width() // 64))
            except tk.TclError:
                self.icon = None

        header = ttk.Frame(root, padding=(PAD, PAD, PAD, 0))
        header.pack(fill='x')
        if self.icon is not None:
            ttk.Label(header, image=self.badge).pack(side='left', padx=(0, 12))
        titles = ttk.Frame(header)
        titles.pack(side='left', fill='x', expand=True)
        self.label(titles, 'ui.title', style='Title.TLabel').pack(anchor='w')
        self.label(titles, 'ui.subtitle', style='Subtitle.TLabel').pack(anchor='w')
        names = [Catalog(code)('language') for code in LANGUAGES]
        self.lang_box = ttk.Combobox(header, values=names, state='readonly', width=10)
        self.lang_box.current(LANGUAGES.index(self.cat.lang))
        self.lang_box.bind('<<ComboboxSelected>>', lambda _e: self.set_language(LANGUAGES[self.lang_box.current()]))
        self.lang_box.pack(side='right', anchor='n')
        ttk.Separator(root).pack(fill='x', pady=(PAD, 0))

        self.body = ttk.Frame(root, padding=PAD)
        self.body.pack(fill='both', expand=True)
        self.screens = {'form': self.build_form(), 'run': self.build_run(), 'finish': self.build_finish()}
        self.screen = None
        self.show('form')
        self.refresh_form()

    # ---- helpers ----------------------------------------------------------------------------------------------------

    def bind(self, widget, option, id):
        self.bound.append((widget, option, id))
        widget.configure(**{option: self.cat(id)})
        return widget

    def label(self, parent, id, **options):
        options.setdefault('wraplength', WIDTH)
        options.setdefault('justify', 'left')
        return self.bind(ttk.Label(parent, **options), 'text', id)

    def button(self, parent, id, command, **options):
        return self.bind(ttk.Button(parent, command=command, **options), 'text', id)

    def set_language(self, lang):
        self.cat.set(lang)
        self.root.title(self.cat('ui.title'))
        for widget, option, id in self.bound:
            widget.configure(**{option: self.cat(id)})
        self.refresh_form()
        self.refresh_run()
        if self.result:
            self.refresh_finish()

    def show(self, name):
        if self.screen:
            self.screens[self.screen].pack_forget()
        self.screen = name
        self.screens[name].pack(fill='both', expand=True)
        self.root.update_idletasks()
        self.root.minsize(self.root.winfo_reqwidth(), self.root.winfo_reqheight())

    # ---- form ---------------------------------------------------------------------------------------------------------

    def build_form(self):
        f = ttk.Frame(self.body)
        bar = ttk.Frame(f)
        bar.pack(side='bottom', fill='x', pady=(14, 0))
        self.button(bar, 'ui.start', self.start, style='Accent.TButton').pack(side='right')
        self.form_error = ttk.Label(bar, style='Err.TLabel', wraplength=WIDTH - 120, justify='left')
        self.form_error.pack(side='left', fill='x')
        self.label(f, 'ui.intro').pack(anchor='w', pady=(0, 8))
        self.label(f, 'ui.notice', style='Notice.TLabel').pack(fill='x', pady=(0, 12))
        grid = ttk.Frame(f)
        grid.pack(fill='x')
        grid.columnconfigure(1, weight=1)
        self.status = {}
        for row, (name, help_id) in enumerate((('rom', 'ui.rom_help'), ('obb', 'ui.obb_help'), ('dest', None))):
            self.label(grid, 'ui.' + name, wraplength=0).grid(row=row * 3, column=0, sticky='w', pady=(6, 0), padx=(0, 10))
            entry = ttk.Entry(grid, textvariable=self.vars[name], width=48)
            entry.grid(row=row * 3, column=1, sticky='ew', pady=(6, 0))
            entry.bind('<FocusOut>', lambda _e: self.refresh_form())
            entry.bind('<Return>', lambda _e: self.refresh_form())
            self.button(grid, 'ui.browse', lambda n=name: self.pick(n)).grid(row=row * 3, column=2, padx=(8, 0),
                                                                             pady=(6, 0))
            self.status[name] = ttk.Label(grid, wraplength=WIDTH - 160, justify='left')
            self.status[name].grid(row=row * 3 + 1, column=1, columnspan=2, sticky='w')
            if help_id:
                self.label(grid, help_id, style='Hint.TLabel', wraplength=WIDTH - 160).grid(
                    row=row * 3 + 2, column=1, columnspan=2, sticky='w', pady=(0, 4))
        option_id = 'ui.shortcut' if os.name == 'nt' else 'ui.menu'
        self.bind(ttk.Checkbutton(f, variable=self.option), 'text', option_id).pack(anchor='w', pady=(12, 0))
        return f

    def pick(self, name):
        if name == 'dest':
            path = filedialog.askdirectory(title=self.cat('ui.pick_dest'), mustexist=False,
                                           initialdir=self.vars['dest'].get() or None)
        else:
            types = {'rom': [(self.cat('ui.type_rom'), '*.nds *.NDS *.zip *.ZIP')],
                     'obb': [(self.cat('ui.type_obb'), '*.obb *.OBB')]}[name]
            path = filedialog.askopenfilename(title=self.cat('ui.pick_' + name),
                                              filetypes=types + [(self.cat('ui.type_all'), '*')])
        if path:
            self.vars[name].set(os.path.normpath(path))
            self.refresh_form()

    def check_files(self):
        """Each field's verdict: (style, text), and whether the setup can start."""
        verdict, ready = {}, True
        rom, obb, dest = (self.vars[n].get().strip() for n in ('rom', 'obb', 'dest'))
        if rom:
            try:
                backend.check_rom(rom)
                verdict['rom'] = ('Ok.TLabel', '✔ ' + self.cat('ui.rom_ok'))
            except backend.Failure as failure:
                verdict['rom'] = ('Err.TLabel', '✖ ' + self.cat(failure.id, **failure.params))
                ready = False
        elif self.layout.has_rom_data():
            verdict['rom'] = ('Hint.TLabel', self.cat('ui.rom_kept'))
        else:
            verdict['rom'] = ('', '')
            ready = False
        if obb:
            try:
                size = backend.check_obb(obb)['size'] // backend.MB
                verdict['obb'] = ('Ok.TLabel', '✔ ' + self.cat('ui.obb_ok', size=size))
            except backend.Failure as failure:
                verdict['obb'] = ('Err.TLabel', '✖ ' + self.cat(failure.id, **failure.params))
                ready = False
        else:
            verdict['obb'] = ('', '')
        verdict['dest'] = ('', '')
        if not dest:
            ready = False
        return verdict, ready

    def refresh_form(self):
        verdict, _ = self.check_files()
        for name, (style, text) in verdict.items():
            self.status[name].configure(style=style or 'TLabel', text=text)
        self.form_error.configure(text='')

    def start(self):
        self.refresh_form()
        verdict, ready = self.check_files()
        if not ready:
            if not self.vars['rom'].get().strip() and not self.layout.has_rom_data():
                self.form_error.configure(text=self.cat('ui.need_rom'))
            elif not self.vars['dest'].get().strip():
                self.form_error.configure(text=self.cat('ui.need_dest'))
            return
        command = [backend_python(), '-m', 'installer', '--dest', self.vars['dest'].get().strip()]
        for name in ('rom', 'obb'):
            if self.vars[name].get().strip():
                command += ['--' + name, self.vars[name].get().strip()]
        if self.option.get():
            command.append('--shortcut' if os.name == 'nt' else '--menu')
        self.launch(command)

    # ---- run ----------------------------------------------------------------------------------------------------------

    def build_run(self):
        f = ttk.Frame(self.body)
        bar = ttk.Frame(f)
        bar.pack(side='bottom', fill='x', pady=(10, 0))
        self.cancel_button = self.button(bar, 'ui.cancel', self.cancel)
        self.cancel_button.pack(side='right')
        self.log_button = self.button(bar, 'ui.show_log', self.toggle_log)
        self.log_button.pack(side='left')
        self.label(f, 'ui.running', style='Heading.TLabel').pack(anchor='w')
        self.steps_box = ttk.Frame(f)
        self.steps_box.pack(fill='x', pady=(10, 10))
        for step in backend.STEPS:
            row = ttk.Frame(self.steps_box)
            row.pack(fill='x', pady=2)
            glyph = tk.Label(row, width=2, font=(self.font, 11))
            glyph.pack(side='left')
            name = self.label(row, 'step.' + step, wraplength=0)
            name.pack(side='left')
            state = ttk.Label(row, style='Hint.TLabel')
            state.pack(side='right')
            self.steps[step] = (glyph, name, state)
        self.phase = ttk.Label(f, style='Hint.TLabel')
        self.phase.pack(anchor='w')
        self.bar = ttk.Progressbar(f, mode='determinate', maximum=1000)
        self.bar.pack(fill='x', pady=(4, 6))
        self.log_frame = ttk.Frame(f)
        self.log = tk.Text(self.log_frame, height=12, wrap='none', state='disabled',
                           font=(self.mono, 9))
        scroll = ttk.Scrollbar(self.log_frame, command=self.log.yview)
        self.log.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right', fill='y')
        self.log.pack(side='left', fill='both', expand=True)
        self.log_open = False
        return f

    def refresh_run(self):
        for step, (glyph, _name, state) in self.steps.items():
            current, reason = self.step_state.get(step, ('pending', None))
            glyph.configure(text=GLYPH[current], fg=COLOR[current])
            state.configure(text=self.cat(reason or 'state.' + current))
        if self.process is not None and self.cancelled:
            self.cancel_button.configure(text=self.cat('ui.cancelling'))

    def toggle_log(self):
        self.log_open = not self.log_open
        if self.log_open:
            self.log_frame.pack(fill='both', expand=True, pady=(6, 0))
            self.bind(self.log_button, 'text', 'ui.hide_log')
        else:
            self.log_frame.pack_forget()
            self.bind(self.log_button, 'text', 'ui.show_log')

    def add_log(self, text):
        self.log_lines.append(text)
        self.log.configure(state='normal')
        self.log.insert('end', text + '\n')
        self.log.see('end')
        self.log.configure(state='disabled')

    def launch(self, command):
        self.cancelled, self.result, self.error, self.exe = False, None, None, None
        self.warnings, self.log_lines, self.step_state = [], [], {}
        self.log.configure(state='normal')
        self.log.delete('1.0', 'end')
        self.log.configure(state='disabled')
        self.bar.configure(mode='determinate', value=0)
        self.phase.configure(text='')
        self.bind(self.cancel_button, 'text', 'ui.cancel')
        self.cancel_button.state(['!disabled'])
        self.refresh_run()
        self.show('run')
        env = dict(os.environ, PYTHONUNBUFFERED='1', PYTHONIOENCODING='utf-8')
        options = {}
        if os.name == 'nt':
            options['creationflags'] = 0x08000000 | subprocess.CREATE_NEW_PROCESS_GROUP   # no console window
        else:
            options['start_new_session'] = True   # the whole build is one process group, cancelled at once
        self.process = subprocess.Popen(command, cwd=str(self.layout.root), env=env, stdout=subprocess.PIPE,
                                        stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, **options)
        threading.Thread(target=self.read_events, args=(self.process,), daemon=True).start()
        self.root.after(POLL_MS, self.poll)

    def read_events(self, process):
        for raw in process.stdout:
            self.events.put(raw.decode('utf-8', 'replace').rstrip('\r\n'))
        self.events.put(None)

    def poll(self):
        finished = False
        try:
            while True:
                line = self.events.get_nowait()
                if line is None:
                    finished = True
                    break
                self.handle(line)
        except queue.Empty:
            pass
        if finished:
            code = self.process.wait()
            self.process = None
            if self.cancelled:
                self.result = 'cancelled'
            elif self.result is None:
                self.result = 'failed'
                self.error = self.error or self.cat('ui.process_died', code=code)
            self.write_log_file()
            self.refresh_finish()
            self.show('finish')
            return
        self.root.after(POLL_MS, self.poll)

    def handle(self, line):
        try:
            event = json.loads(line)
        except ValueError:
            self.add_log(line)
            return
        kind = event.get('type')
        if kind == 'log':
            self.add_log(event.get('text', ''))
        elif kind == 'step':
            self.step_state[event['id']] = (event['state'], event.get('reason'))
            if event['state'] == 'started':
                self.phase.configure(text='')
                self.bar.stop()
                self.bar.configure(mode='indeterminate')
                self.bar.start(12)
            elif event['state'] in ('done', 'skipped'):
                self.bar.stop()
                self.bar.configure(mode='determinate', value=1000)
            self.add_log('== {}: {}'.format(self.cat('step.' + event['id']), self.cat('state.' + event['state'])))
            self.refresh_run()
        elif kind == 'progress':
            total = max(1, int(event.get('total', 1)))
            self.bar.stop()
            self.bar.configure(mode='determinate', value=1000 * int(event.get('done', 0)) // total)
            self.phase.configure(text=self.cat('progress.' + event.get('unit', 'files'), done=event.get('done'),
                                               total=total))
        elif kind == 'warning':
            text = self.cat(event['id'], **event.get('params', {}))
            self.warnings.append(text)
            self.add_log('! ' + text)
        elif kind == 'error':
            self.error = self.cat(event['id'], **event.get('params', {}))
            self.add_log('ERROR: ' + self.error)
        elif kind == 'end':
            self.result = event.get('result')
            self.exe = event.get('exe')

    def cancel(self):
        if self.process is None:
            return
        self.cancelled = True
        self.cancel_button.state(['disabled'])
        self.refresh_run()
        try:
            if os.name == 'nt':
                subprocess.run(['taskkill', '/T', '/F', '/PID', str(self.process.pid)],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
            else:
                os.killpg(self.process.pid, signal.SIGTERM)
        except (OSError, ProcessLookupError):
            pass

    def log_path(self):
        return self.layout.work / 'setup-log.txt'

    def write_log_file(self):
        try:
            self.log_path().parent.mkdir(parents=True, exist_ok=True)
            self.log_path().write_text('\n'.join(self.log_lines) + '\n', encoding='utf-8')
        except OSError:
            pass

    # ---- finish -------------------------------------------------------------------------------------------------------

    def build_finish(self):
        f = ttk.Frame(self.body)
        bar = ttk.Frame(f)
        bar.pack(side='bottom', fill='x', pady=(14, 0))
        self.button(bar, 'ui.close', self.on_close).pack(side='right')
        self.play_button = self.button(bar, 'ui.play', self.play, style='Accent.TButton')
        self.open_button = self.button(bar, 'ui.open_folder', self.open_folder)
        self.back_button = self.button(bar, 'ui.back', lambda: (self.refresh_form(), self.show('form')))
        self.back_button.pack(side='left')
        self.finish_title = ttk.Label(f, style='Title.TLabel', wraplength=WIDTH, justify='left')
        self.finish_title.pack(anchor='w')
        self.finish_text = ttk.Label(f, wraplength=WIDTH, justify='left')
        self.finish_text.pack(anchor='w', pady=(8, 8))
        self.finish_warnings = ttk.Label(f, wraplength=WIDTH, justify='left', foreground='#9a6700')
        self.finish_warnings.pack(anchor='w')
        self.detail_frame = ttk.Frame(f)
        self.detail = tk.Text(self.detail_frame, height=10, wrap='word', font=(self.font, 10), relief='flat',
                              background='#f6f6f6', padx=8, pady=8)
        self.detail.pack(fill='both', expand=True)
        self.copy_button = self.button(self.detail_frame, 'ui.copy', self.copy_detail)
        self.copy_button.pack(anchor='e', pady=(6, 0))
        return f

    def refresh_finish(self):
        ok = self.result == 'ok'
        self.finish_title.configure(text=self.cat({'ok': 'ui.result_ok', 'cancelled': 'ui.result_cancelled'}
                                                  .get(self.result, 'ui.result_failed')))
        if ok:
            text = self.cat('ui.done_text', dest=self.vars['dest'].get().strip())
        elif self.result == 'cancelled':
            text = self.cat('ui.cancelled_text')
        else:
            text = self.cat('ui.failed_text', log=self.log_path())
        self.finish_text.configure(text=text)
        self.finish_warnings.configure(text='\n'.join(self.warnings) if ok else '')
        for button in (self.play_button, self.open_button):
            button.pack_forget()
        self.detail_frame.pack_forget()
        if ok:
            self.play_button.pack(side='right', padx=(0, 8))
            self.open_button.pack(side='right', padx=(0, 8))
        elif self.error:
            self.detail.configure(state='normal')
            self.detail.delete('1.0', 'end')
            self.detail.insert('1.0', self.error)
            self.detail.configure(state='disabled')
            self.detail_frame.pack(fill='both', expand=True, pady=(6, 0))

    def copy_detail(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(self.error or '')

    def play(self):
        if not self.exe:
            return
        options = {'cwd': str(Path(self.exe).parent)}
        if os.name != 'nt':
            options['start_new_session'] = True
        subprocess.Popen([self.exe], **options)
        self.root.after(500, self.root.destroy)

    def open_folder(self):
        folder = str(Path(self.exe).parent) if self.exe else self.vars['dest'].get()
        if os.name == 'nt':
            os.startfile(folder)
        else:
            subprocess.Popen(['xdg-open', folder], start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def on_close(self):
        if self.process is not None:
            if not messagebox.askyesno(self.cat('ui.title'), self.cat('ui.confirm_cancel'), parent=self.root):
                return
            self.cancel()
        self.root.destroy()


def main(argv=None):
    parser = argparse.ArgumentParser(prog='python -m installer.gui')
    parser.add_argument('--lang', choices=LANGUAGES)
    args = parser.parse_args(argv)
    root = tk.Tk()
    App(root, args.lang or system_language())
    root.mainloop()


if __name__ == '__main__':
    main()
