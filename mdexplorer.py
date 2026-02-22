#!/usr/bin/env python3

#    mdexplorer --- View Markdown Files quickly
#    Copyright (C) 2025 GDucpm

#    This program is free software: you can redistribute it and/or modify
#    it under the terms of the GNU General Public License as published by
#    the Free Software Foundation, either version 3 of the License, or
#    (at your option) any later version.

#    This program is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU General Public License for more details.

#    You should have received a copy of the GNU General Public License
#    along with this program.  If not, see <https://www.gnu.org/licenses/>.

import os
# Fixes the bwrap/sandboxing crash on Ubuntu/Debian
os.environ["WEBKIT_DISABLE_SANDBOX_THIS_IS_DANGEROUS"] = "1"

import gi
import markdown
import re

gi.require_version('Gtk', '4.0')
gi.require_version('Adw', '1')
gi.require_version('WebKit', '6.0')
from gi.repository import Gtk, Adw, WebKit, Gio

class MdExplorer(Adw.ApplicationWindow):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        
        self.set_title("com.gducpm.mdexplorer")
        self.set_default_size(1100, 800)
        self.current_path = os.path.expanduser("~")
        self.current_file_path = None

        # --- Adwaita Setup ---
        toolbar_view = Adw.ToolbarView()
        
        # 🍞 The Toast Overlay (must wrap the main content)
        self.toast_overlay = Adw.ToastOverlay()
        self.toast_overlay.set_child(toolbar_view)
        self.set_content(self.toast_overlay)

        header = Adw.HeaderBar()
        toolbar_view.add_top_bar(header)

        # Header View Switcher
        btn_group = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        btn_group.add_css_class("linked")
        self.btn_render = Gtk.ToggleButton(label="Render", active=True)
        self.btn_source = Gtk.ToggleButton(label="Source")
        self.btn_render.connect("toggled", self.on_view_toggled)
        self.btn_source.connect("toggled", self.on_view_toggled)
        btn_group.append(self.btn_render)
        btn_group.append(self.btn_source)
        header.set_title_widget(btn_group)

        # Navigation Split View
        self.split_view = Adw.NavigationSplitView()
        toolbar_view.set_content(self.split_view)

        # Sidebar
        sidebar_page = Adw.NavigationPage.new(Gtk.Label(), "Files")
        self.split_view.set_sidebar(sidebar_page)
        scroll_left = Gtk.ScrolledWindow()
        sidebar_page.set_child(scroll_left)
        
        self.model = Gtk.StringList()
        selection = Gtk.SingleSelection(model=self.model)
        self.list_view = Gtk.ListView(model=selection)
        self.list_view.add_css_class("navigation-sidebar")
        scroll_left.set_child(self.list_view)

        # Content Area
        content_page = Adw.NavigationPage.new(Gtk.Label(), "Reader")
        self.split_view.set_content(content_page)
        self.content_stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        content_page.set_child(self.content_stack)

        # --- Hardened WebKit (No JS) ---
        settings = WebKit.Settings()
        settings.set_enable_javascript(False)
        settings.set_enable_developer_extras(False)
        
        self.webview = WebKit.WebView(settings=settings)
        self.content_stack.add_named(self.webview, "render")

        # Source View
        scroll_source = Gtk.ScrolledWindow()
        self.source_view = Gtk.TextView(editable=False, monospace=True, left_margin=15, top_margin=15)
        scroll_source.set_child(self.source_view)
        self.content_stack.add_named(scroll_source, "source")

        # --- Theme Management ---
        self.style_manager = Adw.StyleManager.get_default()
        self.style_manager.connect("notify::dark", self.on_theme_changed)

        # --- File Logic ---
        factory = Gtk.SignalListItemFactory()
        factory.connect("setup", lambda f, i: i.set_child(Gtk.Label(xalign=0, margin_start=10)))
        factory.connect("bind", lambda f, i: i.get_child().set_text(i.get_item().get_string()))
        self.list_view.set_factory(factory)
        self.list_view.connect("activate", self.on_item_activated)

        self.refresh_list()

    def send_toast(self, message):
        """Helper to pop a toast notification"""
        toast = Adw.Toast.new(message)
        toast.set_timeout(3) # 3 seconds
        self.toast_overlay.add_toast(toast)

    def refresh_list(self):
        items = [".", ".."]
        try:
            files = sorted([f for f in os.listdir(self.current_path) 
                           if os.path.isdir(os.path.join(self.current_path, f)) or f.endswith(".md")])
            items.extend(files)
        except Exception as e:
            self.send_toast(f"ERROR OCCURRED: {e}")
        self.model.splice(0, self.model.get_n_items(), items)

    def on_item_activated(self, list_view, position):
        name = self.model.get_string(position)
        if name == ".": return
        new_path = os.path.normpath(os.path.join(self.current_path, name))
        if os.path.isdir(new_path):
            self.current_path = new_path
            self.refresh_list()
        elif name.endswith(".md"):
            self.current_file_path = new_path
            self.load_md(new_path)

    def on_theme_changed(self, manager, pspec):
        if self.current_file_path:
            self.load_md(self.current_file_path)

    def load_md(self, path):
        try:
            with open(path, 'r', encoding='utf-8') as f:
                text = f.read()
            self.source_view.get_buffer().set_text(text)
            
            is_dark = self.style_manager.get_dark()
            accent = "#dc3545" # Bootstrap Danger Red
            
            if is_dark:
                bg, fg, code_bg = "#242424", "#ffffff", "#303030"
                secondary_accent = "#dc3545"
            else:
                bg, fg, code_bg = "#ffffff", "#2e3436", "#f6f6f6"
                secondary_accent = "#dc3545"

            html_body = markdown.markdown(text, extensions=['tables', 'fenced_code'])
            
            full_html = f"""
            <html>
                <head>
                    <style>
                        body {{ font-family: sans-serif; line-height: 1.6; padding: 45px; background-color: {bg}; color: {fg}; }}
                        h1, h2, h3 {{ color: {accent}; border-bottom: 2px solid {accent}33; padding-bottom: 8px; }}
                        code {{ background: {code_bg}; padding: 3px 6px; border-radius: 5px; font-family: monospace; color: {secondary_accent}; }}
                        pre {{ background: {code_bg}; padding: 18px; border-radius: 10px; border: 1px solid {accent}44; }}
                        table {{ border-collapse: collapse; width: 100%; margin: 24px 0; }}
                        th, td {{ border: 1px solid {accent}44; padding: 10px; text-align: left; }}
                        th {{ background-color: {accent}11; color: {accent}; }}
                        blockquote {{ border-left: 6px solid {accent}; padding-left: 20px; color: #888; font-style: italic; background-color: {accent}08; }}
                    </style>
                </head>
                <body>{html_body}</body>
            </html>
            """
            self.webview.load_html(full_html, "file://")
        except Exception as e:
            self.send_toast(f"Error: System says '{e}'")

    def on_view_toggled(self, btn):
        if btn == self.btn_render and btn.get_active():
            self.btn_source.set_active(False)
            self.content_stack.set_visible_child_name("render")
        elif btn == self.btn_source and btn.get_active():
            self.btn_render.set_active(False)
            self.content_stack.set_visible_child_name("source")

class MyApp(Adw.Application):
    def __init__(self):
        super().__init__(application_id="com.gducpm.mdexplorer")
    def do_activate(self):
        win = MdExplorer(application=self)
        win.present()

app = MyApp()
app.run(None)
