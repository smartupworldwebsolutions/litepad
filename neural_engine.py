import hashlib
import json
import math
import os
import re
import time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOCAL_APP_DATA = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
DATA_DIR = os.path.join(LOCAL_APP_DATA, "LitePad")
os.makedirs(DATA_DIR, exist_ok=True)
BRAIN_FILE = os.path.join(DATA_DIR, "litepad_brain.json")
_LEGACY_BRAIN_FILE = os.path.join(BASE_DIR, "litepad_brain.json")
if not os.path.exists(BRAIN_FILE) and os.path.isfile(_LEGACY_BRAIN_FILE):
    try:
        with open(_LEGACY_BRAIN_FILE, "r", encoding="utf-8") as _src, open(BRAIN_FILE, "w", encoding="utf-8") as _dst:
            _dst.write(_src.read())
    except OSError:
        pass

MAX_SCAN_CHARS = 500_000
MAX_SCAN_LINES = 10_000
MAX_PREDICT_DOC_CHARS = 200_000

SNIPPETS = {
    "php": {
        "php": "<?php\n    $0\n?>",
        "phpi": "<?php $0 ?>",
        "echo": "<?php echo htmlspecialchars( $0, ENT_QUOTES, 'UTF-8' ); ?>",
        "if": "if ( $1 ) {\n    $0\n}",
        "ifelse": "if ( $1 ) {\n    $2\n} else {\n    $0\n}",
        "foreach": "foreach ( $1 as $2 ) {\n    $0\n}",
        "while": "while ( $1 ) {\n    $0\n}",
        "fn": "function $1( $2 ) {\n    $0\n}",
        "class": "class $1 {\n    public function __construct( $2 ) {\n        $0\n    }\n}",
        "try": "try {\n    $0\n} catch ( \\Throwable $e ) {\n    error_log( $e->getMessage() );\n}",
    },
    "html": {
        "html": "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n    <meta charset=\"UTF-8\">\n    <meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\">\n    <title>$1</title>\n</head>\n<body>\n    $0\n</body>\n</html>",
        "div": "<div class=\"$1\">\n    $0\n</div>",
        "section": "<section class=\"$1\">\n    $0\n</section>",
        "a": "<a href=\"$1\">$0</a>",
        "img": "<img src=\"$1\" alt=\"$0\">",
        "link": "<link rel=\"stylesheet\" href=\"$0\">",
        "script": "<script src=\"$0\"></script>",
        "form": "<form action=\"$1\" method=\"POST\">\n    $0\n</form>",
        "ul": "<ul>\n    <li>$0</li>\n</ul>",
    },
    "css": {
        "flex": "display: flex;\njustify-content: space-between;\nalign-items: center;\n$0",
        "grid": "display: grid;\ngrid-template-columns: repeat(3, 1fr);\ngap: 20px;\n$0",
        "media": "@media (max-width: 768px) {\n    $0\n}",
        "root": ":root {\n    --primary: $1;\n    $0\n}",
    },
    "javascript": {
        "fn": "function $1($2) {\n    $0\n}",
        "afn": "async function $1($2) {\n    $0\n}",
        "fetch": "const res = await fetch('$1');\nconst data = await res.json();\n$0",
        "clg": "console.log($0);",
        "dom": "document.addEventListener('DOMContentLoaded', () => {\n    $0\n});",
        "try": "try {\n    $0\n} catch (err) {\n    console.error(err);\n}",
    },
    "python": {
        "def": "def $1($2):\n    $0",
        "class": "class $1:\n    def __init__(self$2):\n        $0",
        "main": "if __name__ == '__main__':\n    $0",
        "with": "with open('$1', 'r', encoding='utf-8') as f:\n    $0",
        "try": "try:\n    $0\nexcept Exception as e:\n    print(e)",
    },
    "sql": {
        "sel": "SELECT $0 FROM $1 WHERE $2;",
        "ins": "INSERT INTO $1 ($2) VALUES ($0);",
        "upd": "UPDATE $1 SET $2 WHERE $0;",
        "del": "DELETE FROM $1 WHERE $0;",
    },
    "cpp": {
        "main": "int main() {\n    $0\n    return 0;\n}",
        "for": "for (int i = 0; i < $1; ++i) {\n    $0\n}",
    },
}

FRAMEWORK_SNIPPETS = {
    "wordpress": {
        "html": "<!DOCTYPE html>\n<html <?php language_attributes(); ?>>\n<head>\n    <meta charset=\"<?php bloginfo( 'charset' ); ?>\">\n    <meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\">\n    <?php wp_head(); ?>\n</head>\n<body <?php body_class(); ?>>\n<?php wp_body_open(); ?>\n    $0\n<?php wp_footer(); ?>\n</body>\n</html>",
        "loop": "<?php if ( have_posts() ) : while ( have_posts() ) : the_post(); ?>\n    $0\n<?php endwhile; endif; ?>",
        "wpquery": "$query = new WP_Query( array(\n    'post_type'      => '$1',\n    'posts_per_page' => 10,\n) );\nif ( $query->have_posts() ) : while ( $query->have_posts() ) : $query->the_post();\n    $0\nendwhile; wp_reset_postdata(); endif;",
        "action": "add_action( '$1', '$0' );",
        "filter": "add_filter( '$1', '$0' );",
        "enqueue": "wp_enqueue_style( '$1', get_stylesheet_uri(), array(), '1.0.0' );\nwp_enqueue_script( '$1-js', get_template_directory_uri() . '/js/app.js', array(), '1.0.0', true );",
        "echo": "<?php echo esc_html( $0 ); ?>",
    },
    "laravel": {
        "route": "Route::get('/$1', [$2::class, '$0'])->name('$1');",
        "controller": "public function $1(Request $request)\n{\n    $0\n    return view('$1');\n}",
        "migration": "Schema::create('$1', function (Blueprint $table) {\n    $table->id();\n    $0\n    $table->timestamps();\n});",
        "eloquent": "$$1 = $2::where('$3', $4)->latest()->get();",
        "blade": "@if($1)\n    $0\n@endif",
        "bforeach": "@foreach($$1 as $$2)\n    $0\n@endforeach",
    },
    "react": {
        "rfc": "import React, { useState, useEffect } from 'react';\n\nexport default function $1() {\n    const [state, setState] = useState(null);\n    return (\n        <div>\n            $0\n        </div>\n    );\n}",
        "uef": "useEffect(() => {\n    $0\n}, []);",
        "ust": "const [$1, set$1] = useState($0);",
    },
    "vue": {
        "vbase": "<script setup>\nimport { ref, onMounted } from 'vue';\n$0\n</script>\n\n<template>\n    <div></div>\n</template>",
    },
    "django": {
        "view": "def $1(request):\n    context = {}\n    return render(request, '$0.html', context)",
        "model": "class $1(models.Model):\n    name = models.CharField(max_length=255)\n    created_at = models.DateTimeField(auto_now_add=True)\n\n    def __str__(self):\n        return self.name",
    },
}

STDLIB_COMPLETIONS = {
    "php": [
        "<?php", "?>", "echo", "return", "function", "class", "public", "private",
        "protected", "static", "namespace", "use", "require_once", "include_once",
        "isset(", "empty(", "array(", "count(", "in_array(", "explode(", "implode(",
        "str_replace(", "preg_match(", "preg_replace(", "json_encode(", "json_decode(",
        "sprintf(", "printf(", "var_dump(", "die(", "exit;", "foreach", "try", "catch",
    ],
    "html": [
        "<!DOCTYPE html>", "<html lang=\"en\">", "</html>", "<head>", "</head>",
        "<meta charset=\"UTF-8\">", "<title>", "</title>", "<link rel=\"stylesheet\" href=\"\">",
        "<script src=\"\"></script>", "<body>", "</body>", "<header>", "</header>",
        "<nav>", "</nav>", "<main>", "</main>", "<section>", "</section>",
        "<article>", "</article>", "<footer>", "</footer>", "<div class=\"\">", "</div>",
        "<h1>", "</h1>", "<h2>", "</h2>", "<p>", "</p>", "<a href=\"\">", "</a>",
        "<img src=\"\" alt=\"\">", "<ul>", "</ul>", "<li>", "</li>", "<form>", "</form>",
        "<input type=\"text\" name=\"\">", "<button type=\"submit\">", "</button>",
    ],
    "css": [
        "display: flex;", "display: grid;", "display: block;", "display: none;",
        "flex-direction: column;", "justify-content: center;", "justify-content: space-between;",
        "align-items: center;", "gap: 16px;", "grid-template-columns: repeat(3, 1fr);",
        "position: relative;", "position: absolute;", "position: fixed;",
        "width: 100%;", "max-width: 1200px;", "margin: 0 auto;", "padding: 0;",
        "box-sizing: border-box;", "background-color: ", "color: ", "font-size: 16px;",
        "line-height: 1.6;", "border-radius: 6px;", "transition: all 0.2s ease;",
    ],
    "javascript": [
        "const ", "let ", "function ", "async function ", "await ", "return ",
        "document.querySelector(", "document.querySelectorAll(", "document.getElementById(",
        "addEventListener(", "fetch(", "response.json()", "JSON.stringify(", "JSON.parse(",
        "localStorage.getItem(", "localStorage.setItem(", "console.log(", "try {", "catch (error) {",
    ],
    "python": [
        "def __init__(self):", "def ", "class ", "import os", "import sys", "import json",
        "from pathlib import Path", "if __name__ == '__main__':", "with open(",
        "try:", "except Exception as e:", "return ", "isinstance(", "enumerate(", "print(",
    ],
    "sql": [
        "SELECT ", "FROM ", "WHERE ", "INNER JOIN ", "LEFT JOIN ", "GROUP BY ",
        "ORDER BY ", "LIMIT ", "INSERT INTO ", "VALUES (", "UPDATE ", "SET ",
        "DELETE FROM ", "CREATE TABLE ", "PRIMARY KEY", "AUTO_INCREMENT", "NOT NULL",
    ],
    "cpp": [
        "#include <iostream>", "#include <vector>", "#include <string>", "std::cout",
        "std::endl", "std::vector<", "std::string", "int main()", "return 0;", "nullptr",
    ],
    "json": ["true", "false", "null"],
}

SLEEPING_FRAMEWORKS = {
    "wordpress": {
        "completions": [
            "get_header();", "get_footer();", "get_sidebar();", "get_template_part(",
            "have_posts()", "the_post();", "the_title();", "the_content();", "the_excerpt();",
            "the_permalink();", "the_ID();", "post_class();", "body_class();",
            "wp_head();", "wp_footer();", "wp_body_open();", "language_attributes();",
            "bloginfo(", "esc_html(", "esc_html_e(", "esc_attr(", "esc_attr_e(",
            "esc_url(", "wp_kses_post(", "sanitize_text_field(", "add_action(",
            "add_filter(", "do_action(", "apply_filters(", "wp_enqueue_style(",
            "wp_enqueue_script(", "get_template_directory_uri()", "get_stylesheet_uri()",
            "get_option(", "update_option(", "get_post_meta(", "update_post_meta(",
            "WP_Query(", "wp_reset_postdata();", "is_front_page()", "is_single()",
            "is_page()", "is_archive()", "is_admin()", "absint(", "wp_nonce_field(",
            "wp_verify_nonce(", "current_user_can(", "the_custom_logo();", "register_post_type(",
        ],
        "corpus": """
        <?php
        get_header();
        if ( have_posts() ) :
            while ( have_posts() ) :
                the_post();
                the_ID();
                post_class();
                the_permalink();
                the_title();
                the_excerpt();
                the_content();
            endwhile;
            the_posts_pagination();
        else :
            esc_html_e( 'No posts found.', 'text-domain' );
        endif;
        get_footer();
        add_action( 'init', 'custom_setup' );
        add_action( 'wp_enqueue_scripts', 'theme_assets' );
        add_filter( 'the_content', 'custom_filter' );
        wp_enqueue_style( 'main-style', get_stylesheet_uri() );
        wp_enqueue_script( 'main-script', get_template_directory_uri() . '/js/app.js', array(), '1.0', true );
        ?>
        """
    },
    "laravel": {
        "completions": [
            "Route::get(", "Route::post(", "Route::put(", "Route::delete(", "Route::middleware(",
            "Request $request", "$request->validate([", "$request->input(", "return view(",
            "return response()->json(", "return redirect()->route(", "Auth::user()", "Auth::id()",
            "DB::table(", "Schema::create(", "$table->id();", "$table->string(",
            "$table->text(", "$table->foreignId(", "$table->timestamps();", "->constrained()",
            "->onDelete('cascade')", "Model::findOrFail(", "Model::where(", "->with(",
            "->paginate(", "->firstOrFail()", "Artisan::call(", "Log::info(", "Cache::remember(",
            "@extends('layouts.app')", "@section('content')", "@endsection", "@csrf", "@method('PUT')",
        ],
        "corpus": """
        <?php
        namespace App\\Http\\Controllers;
        use Illuminate\\Http\\Request;
        use Illuminate\\Support\\Facades\\Auth;
        use Illuminate\\Support\\Facades\\DB;
        class PostController extends Controller {
            public function index() {
                $posts = Post::with('user')->latest()->paginate(15);
                return view('posts.index', compact('posts'));
            }
            public function store(Request $request) {
                $validated = $request->validate(['title' => 'required|string|max:255']);
                Post::create($validated);
                return redirect()->route('posts.index')->with('success', 'Created');
            }
        }
        ?>
        """
    },
    "react": {
        "completions": [
            "useState(", "useEffect(", "useRef(", "useMemo(", "useCallback(", "useContext(",
            "export default function ", "className=", "onClick={() => ", "onChange={(e) => ",
            "React.Fragment", "createContext(", "useReducer(", "next/link", "next/image",
        ],
        "corpus": """
        import React, { useState, useEffect } from 'react';
        export default function App() {
            const [items, setItems] = useState([]);
            useEffect(() => { fetch('/api/items').then(r => r.json()).then(setItems); }, []);
            return <div className="container">{items.map(i => <span key={i.id}>{i.name}</span>)}</div>;
        }
        """
    },
    "vue": {
        "completions": [
            "ref(", "reactive(", "computed(", "watch(", "onMounted(", "defineProps(",
            "defineEmits(", "v-if=", "v-for=", "v-model=", "@click=", ":class=",
        ],
        "corpus": """
        import { ref, computed, onMounted } from 'vue';
        const count = ref(0);
        const doubled = computed(() => count.value * 2);
        onMounted(() => { console.log(count.value); });
        """
    },
    "django": {
        "completions": [
            "models.Model", "models.CharField(", "models.TextField(", "models.IntegerField(",
            "models.ForeignKey(", "models.DateTimeField(", "render(request,", "redirect(",
            "get_object_or_404(", "JsonResponse(", "login_required", "urlpatterns = [", "path(",
        ],
        "corpus": """
        from django.db import models
        from django.shortcuts import render, get_object_or_404, redirect
        def detail(request, pk):
            obj = get_object_or_404(Item, pk=pk)
            return render(request, 'detail.html', {'obj': obj})
        """
    },
}

SEED_CORPUS = {
    "php": """
    <?php
    declare(strict_types=1);
    namespace App\\Services;
    class DataProcessor {
        private array $items = [];
        public function __construct(array $items = []) {
            $this->items = $items;
        }
        public function filterActive(): array {
            return array_filter($this->items, fn($item) => !empty($item['active']));
        }
    }
    if (isset($_POST['submit'])) {
        $clean = htmlspecialchars($_POST['name'] ?? '', ENT_QUOTES, 'UTF-8');
        echo json_encode(['status' => 'ok', 'name' => $clean]);
    }
    ?>
    """,
    "html": """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Document</title>
        <link rel="stylesheet" href="style.css">
    </head>
    <body>
        <header class="site-header"><nav class="main-nav"><ul><li><a href="#">Home</a></li></ul></nav></header>
        <main id="primary" class="site-main">
            <section class="hero"><div class="container"><h1>Heading</h1><p>Paragraph</p></div></section>
        </main>
        <footer class="site-footer"></footer>
        <script src="app.js"></script>
    </body>
    </html>
    """,
    "css": """
    :root { --primary: #272822; --accent: #A6E22E; }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body { font-family: sans-serif; line-height: 1.6; color: #333; background-color: #fff; }
    .container { max-width: 1200px; margin: 0 auto; padding: 0 16px; display: flex; justify-content: space-between; align-items: center; }
    .grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 20px; }
    @media (max-width: 768px) { .container { flex-direction: column; } }
    """,
    "javascript": """
    document.addEventListener('DOMContentLoaded', () => {
        const form = document.querySelector('#main-form');
        async function fetchData(url) {
            try {
                const response = await fetch(url);
                return await response.json();
            } catch (err) {
                console.error(err);
            }
        }
    });
    """,
    "python": """
    import os
    import sys
    import json
    from pathlib import Path

    class AppManager:
        def __init__(self, root_dir: str):
            self.root_dir = Path(root_dir)

        def load_config(self, filename: str) -> dict:
            path = self.root_dir / filename
            if not path.exists():
                return {}
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)

    if __name__ == '__main__':
        manager = AppManager('.')
        print(manager.load_config('config.json'))
    """,
    "sql": """
    CREATE TABLE users (
        id INT PRIMARY KEY AUTO_INCREMENT,
        username VARCHAR(100) NOT NULL,
        email VARCHAR(255) NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    SELECT id, username, email FROM users WHERE active = 1 ORDER BY created_at DESC LIMIT 50;
    INSERT INTO users (username, email) VALUES ('admin', 'admin@example.com');
    UPDATE users SET active = 1 WHERE id = 1;
    """,
    "cpp": """
    #include <iostream>
    #include <vector>
    #include <string>
    int main() {
        std::vector<std::string> items = {"alpha", "beta"};
        for (const auto& item : items) {
            std::cout << item << std::endl;
        }
        return 0;
    }
    """
}

TOKEN_PATTERN = re.compile(
    r"<\?php|\?>|</?[A-Za-z][A-Za-z0-9\-]*|[A-Za-z_$][A-Za-z0-9_\-]*|[{}()\[\];:,=<>!+\-*/]+"
)


def tokenize_code(text):
    return TOKEN_PATTERN.findall(text)


def compute_text_hash(text):
    if not text:
        return ""
    return hashlib.blake2b(text.encode("utf-8", errors="replace"), digest_size=12).hexdigest()


class NeuralCodeBrain:
    """Pre-trained multi-language neural engine with sleeping framework & error packages."""

    ERROR_PACKAGES = ("php", "python", "javascript", "css", "html", "json", "cpp")

    def __init__(self, brain_path=BRAIN_FILE):
        self.brain_path = brain_path
        self.ext_to_lang = {
            ".php": "php", ".html": "html", ".htm": "html",
            ".css": "css", ".scss": "css",
            ".js": "javascript", ".ts": "javascript", ".jsx": "javascript", ".tsx": "javascript",
            ".py": "python", ".sql": "sql", ".json": "json",
            ".c": "cpp", ".cpp": "cpp", ".h": "cpp", ".java": "cpp", ".cs": "cpp",
        }
        self.weights = [3.4, 2.2, 1.0, 2.8]
        self.bias = -1.6
        self.models = {}
        self.framework_models = {}
        self.workspace_frameworks = set()
        self.active_error_packages = []
        self.editor_states = {}
        self.load_or_init()

    def _default_editor_state(self):
        return {
            "lang": "plain",
            "file_path": None,
            "active_packages": [],
            "cached_errors": [],
            "text_hash": "",
            "large_file": False,
            "last_eval_ts": 0.0,
        }

    def get_editor_state(self, editor_key):
        if editor_key is None:
            return self._default_editor_state()
        return dict(self.editor_states.get(editor_key) or self._default_editor_state())

    def reset_editor_state(self, editor_key):
        if editor_key is not None and editor_key in self.editor_states:
            del self.editor_states[editor_key]
        if editor_key is None:
            self.active_error_packages = []

    clear_editor_state = reset_editor_state

    def get_active_error_packages(self, editor_key=None):
        if editor_key is not None:
            st = self.editor_states.get(editor_key)
            return list(st.get("active_packages") or []) if st else []
        return list(self.active_error_packages)

    def cache_editor_errors(self, editor_key, errors, lang=None, file_path=None, text=None):
        if editor_key is None:
            return
        st = dict(self.editor_states.get(editor_key) or self._default_editor_state())
        if lang is not None:
            st["lang"] = (lang or "plain").lower()
        if file_path is not None or st.get("file_path") is not None:
            st["file_path"] = file_path
        if text is not None:
            st["text_hash"] = compute_text_hash(text)
        st["cached_errors"] = list(errors or [])
        st["last_eval_ts"] = time.monotonic()
        self.editor_states[editor_key] = st

    def is_large_text(self, text):
        if not text:
            return False
        if len(text) > MAX_SCAN_CHARS:
            return True
        if text.count("\n") >= MAX_SCAN_LINES:
            return True
        return False

    def _empty_lang_model(self):
        return {"unigrams": {}, "bigrams": {}, "trigrams": {}, "total_tokens": 0}

    def _train_into_model(self, model_dict, text):
        tokens = tokenize_code(text)
        if len(tokens) < 2:
            return
        for i, tok in enumerate(tokens):
            model_dict["unigrams"][tok] = model_dict["unigrams"].get(tok, 0) + 1
            model_dict["total_tokens"] += 1
            if i >= 1:
                bg = f"{tokens[i-1]}|||{tok}"
                model_dict["bigrams"][bg] = model_dict["bigrams"].get(bg, 0) + 1
            if i >= 2:
                tg = f"{tokens[i-2]}|||{tokens[i-1]}|||{tok}"
                model_dict["trigrams"][tg] = model_dict["trigrams"].get(tg, 0) + 1

    def load_or_init(self):
        for fw, pack in FRAMEWORK_SNIPPETS.items():
            fm = self._empty_lang_model()
            fw_data = SLEEPING_FRAMEWORKS.get(fw, {})
            if fw_data.get("corpus"):
                self._train_into_model(fm, fw_data["corpus"])
            self.framework_models[fw] = fm

        if os.path.isfile(self.brain_path):
            try:
                with open(self.brain_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.models = data.get("models", {})
                    self.weights = data.get("weights", self.weights)
                    if self.models:
                        return
            except Exception:
                pass
        for lang, code in SEED_CORPUS.items():
            self.train_text(lang, code, save=False)
        self.save()

    def save(self):
        try:
            with open(self.brain_path, "w", encoding="utf-8") as f:
                json.dump({"weights": self.weights, "models": self.models}, f)
        except OSError:
            pass

    def scan_workspace_frameworks(self, folder_paths):
        detected = set()
        for folder in folder_paths:
            if not folder or not os.path.isdir(folder):
                continue
            norm = os.path.normpath(folder).lower()
            if "wp-content" in norm or "wordpress" in norm:
                detected.add("wordpress")
            if os.path.exists(os.path.join(folder, "wp-config.php")) or os.path.isdir(os.path.join(folder, "wp-content")):
                detected.add("wordpress")
            if os.path.exists(os.path.join(folder, "artisan")) and os.path.isdir(os.path.join(folder, "app")):
                detected.add("laravel")
            if os.path.exists(os.path.join(folder, "manage.py")):
                detected.add("django")
            pkg_json = os.path.join(folder, "package.json")
            if os.path.isfile(pkg_json):
                try:
                    with open(pkg_json, "r", encoding="utf-8", errors="ignore") as f:
                        pkg_txt = f.read().lower()
                        if '"react"' in pkg_txt or '"next"' in pkg_txt:
                            detected.add("react")
                        if '"vue"' in pkg_txt or '"nuxt"' in pkg_txt:
                            detected.add("vue")
                except OSError:
                    pass
        self.workspace_frameworks = detected
        return sorted(detected)

    def detect_active_frameworks(self, text, file_path=None):
        active = set(self.workspace_frameworks)
        fp = (file_path or "").lower().replace("\\", "/")
        sample = (text or "")[:3000]

        if any(k in fp for k in ("/wp-content/", "/themes/", "/plugins/", "functions.php", "wp-config.php")) or any(
            k in sample for k in ("wp_head", "get_header", "have_posts", "add_action", "add_filter", "WP_Query", "ABSPATH")
        ):
            active.add("wordpress")

        if fp.endswith(".blade.php") or any(k in fp for k in ("/app/http/", "/routes/web.php", "/database/migrations/")) or any(
            k in sample for k in ("Illuminate\\", "Route::", "Schema::", "@extends", "@section", "Eloquent")
        ):
            active.add("laravel")

        if fp.endswith((".jsx", ".tsx")) or any(k in sample for k in ("from 'react'", 'from "react"', "useState(", "useEffect(")):
            active.add("react")

        if fp.endswith(".vue") or "from 'vue'" in sample or 'from "vue"' in sample:
            active.add("vue")

        if any(k in fp for k in ("models.py", "views.py", "urls.py", "settings.py")) or "from django" in sample:
            active.add("django")

        return active

    def detect_active_error_packages(self, text, lang="plain", file_path=None, editor_key=None, debounce_ms=0):
        lang = (lang or "plain").lower()
        prev = self.get_editor_state(editor_key) if editor_key is not None else None
        now_ms = time.monotonic() * 1000.0

        if not text or not text.strip():
            if editor_key is not None:
                self.editor_states[editor_key] = {
                    "lang": lang,
                    "file_path": file_path,
                    "active_packages": [],
                    "cached_errors": [],
                    "text_hash": "",
                    "large_file": False,
                    "last_eval_ts": now_ms,
                }
            else:
                self.active_error_packages = []
            return []

        if self.is_large_text(text):
            if editor_key is not None:
                self.editor_states[editor_key] = {
                    "lang": lang,
                    "file_path": file_path,
                    "active_packages": [],
                    "cached_errors": [],
                    "text_hash": compute_text_hash(text),
                    "large_file": True,
                    "last_eval_ts": now_ms,
                }
            else:
                self.active_error_packages = []
            return []

        text_hash = compute_text_hash(text)
        if (
            prev is not None
            and not prev.get("large_file")
            and prev.get("text_hash") == text_hash
            and prev.get("lang") == lang
            and prev.get("file_path") == file_path
        ):
            pkgs = list(prev.get("active_packages") or [])
            self.active_error_packages = pkgs
            return pkgs

        if (
            debounce_ms > 0
            and prev is not None
            and prev.get("last_eval_ts", 0.0) > 0.0
            and (now_ms - prev["last_eval_ts"]) < debounce_ms
            and prev.get("lang") == lang
            and prev.get("file_path") == file_path
        ):
            pkgs = list(prev.get("active_packages") or [])
            self.active_error_packages = pkgs
            return pkgs

        packages = []
        ext = os.path.splitext(file_path)[1].lower() if file_path else ""

        has_php_tags = bool(re.search(r"<\?(?:php|=|\s)", text))
        if has_php_tags:
            packages.append("php")

        if lang == "python" or ext == ".py":
            packages.append("python")
        elif not has_php_tags and re.search(r"(?m)^\s*(def\s+\w+\s*\(|class\s+\w+.*:|from\s+\w+\s+import\s+|import\s+\w+)", text):
            packages.append("python")

        stripped = text.strip()
        if lang == "json" or ext == ".json":
            packages.append("json")
        elif not has_php_tags and ((stripped.startswith("{") and stripped.endswith("}")) or (stripped.startswith("[") and stripped.endswith("]"))):
            if re.search(r'"[^"]+"\s*:', stripped):
                packages.append("json")

        if lang == "css" or ext in (".css", ".scss", ".less"):
            packages.append("css")
        elif re.search(r"<style\b[^>]*>", text, re.I):
            packages.append("css")

        if lang == "javascript" or ext in (".js", ".ts", ".jsx", ".tsx"):
            packages.append("javascript")
        elif re.search(r"<script\b[^>]*>", text, re.I):
            packages.append("javascript")

        if lang in ("html", "xml") or ext in (".html", ".htm", ".xml"):
            packages.append("html")
        elif has_php_tags and re.search(r"<(?:!DOCTYPE|html|head|body|div|section|article|aside|header|footer|main|nav|form|table|thead|tbody|tr|td|th|ul|ol|li|label|button|select|textarea|figure|blockquote|p|a|span|h[1-6])\b", text, re.I):
            packages.append("html")

        if lang == "cpp" or ext in (".c", ".cpp", ".h", ".hpp", ".java", ".cs"):
            packages.append("cpp")

        seen = set()
        ordered = []
        for p in packages:
            if p not in seen:
                seen.add(p)
                ordered.append(p)

        self.active_error_packages = ordered
        if editor_key is not None:
            cached_errs = list(prev.get("cached_errors") or []) if (prev and prev.get("text_hash") == text_hash) else []
            self.editor_states[editor_key] = {
                "lang": lang,
                "file_path": file_path,
                "active_packages": list(ordered),
                "cached_errors": cached_errs,
                "text_hash": text_hash,
                "large_file": False,
                "last_eval_ts": now_ms,
            }
        return ordered

    def register_language(self, name, extensions, tokens, pairs=None):
        name = name.lower()
        for ext in extensions:
            self.ext_to_lang[ext.lower()] = name
        sample = " ".join(tokens)
        if pairs:
            for k, vals in pairs.items():
                for v in vals:
                    sample += f" {k} {v}"
        self.train_text(name, sample, save=False)

    def register_snippet(self, lang, trigger, body):
        lang = lang.lower()
        if lang not in SNIPPETS:
            SNIPPETS[lang] = {}
        SNIPPETS[lang][trigger.lower()] = body

    def lang_for_file(self, file_path, fallback="plain"):
        if file_path:
            ext = os.path.splitext(file_path)[1].lower()
            if ext in self.ext_to_lang:
                return self.ext_to_lang[ext]
        return fallback

    def expand_snippet(self, trigger, lang, text="", file_path=None):
        trig = trigger.strip().lower()
        if not trig:
            return None
        resolved = self.lang_for_file(file_path, lang)
        active_fws = self.detect_active_frameworks(text, file_path)

        for fw in active_fws:
            fw_snips = FRAMEWORK_SNIPPETS.get(fw, {})
            if trig in fw_snips:
                return fw_snips[trig]

        search_order = [resolved]
        if resolved == "php":
            search_order.append("html")
        for l in ("html", "php", "javascript", "css", "python", "sql", "cpp"):
            if l not in search_order:
                search_order.append(l)
        for l in search_order:
            lang_snips = SNIPPETS.get(l, {})
            if trig in lang_snips:
                return lang_snips[trig]
        return None

    def train_text(self, lang, text, save=True):
        lang = lang.lower()
        if lang not in self.models:
            self.models[lang] = self._empty_lang_model()
        self._train_into_model(self.models[lang], text)
        if save:
            self.save()

    def train_folder(self, folder_path):
        files_trained = 0
        skip_dirs = {".git", "node_modules", "__pycache__", "venv", ".venv", "vendor", "dist", "build"}
        for root, dirs, filenames in os.walk(folder_path):
            dirs[:] = [d for d in dirs if d not in skip_dirs]
            for fn in filenames:
                ext = os.path.splitext(fn)[1].lower()
                if ext in self.ext_to_lang:
                    lang = self.ext_to_lang[ext]
                    fpath = os.path.join(root, fn)
                    try:
                        if os.path.getsize(fpath) > 512_000:
                            continue
                        with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
                            self.train_text(lang, f.read(), save=False)
                            files_trained += 1
                    except OSError:
                        pass
        self.save()
        return files_trained

    def _sigmoid(self, z):
        return 1.0 / (1.0 + math.exp(-max(-20.0, min(20.0, z))))

    def predict_next(self, lang, context_tokens, prefix="", doc_tokens=None, doc_text="", file_path=None, limit=16):
        resolved_lang = self.lang_for_file(file_path, lang)
        m = self.models.get(resolved_lang, self._empty_lang_model())
        bounded_doc = (doc_text or "")[:MAX_PREDICT_DOC_CHARS]
        active_fws = self.detect_active_frameworks(bounded_doc, file_path)

        vocab = set(m["unigrams"].keys())
        vocab.update(STDLIB_COMPLETIONS.get(resolved_lang, []))
        if resolved_lang == "php":
            vocab.update(STDLIB_COMPLETIONS.get("html", []))

        active_fm_list = []
        for fw in active_fws:
            fw_pack = SLEEPING_FRAMEWORKS.get(fw, {})
            vocab.update(fw_pack.get("completions", []))
            if fw in self.framework_models:
                active_fm_list.append(self.framework_models[fw])

        if doc_tokens:
            vocab.update(doc_tokens)

        prev1 = context_tokens[-1] if len(context_tokens) >= 1 else ""
        prev2 = context_tokens[-2] if len(context_tokens) >= 2 else ""
        total = max(1, m["total_tokens"])
        pref_low = prefix.lower()

        scored = []
        for cand in vocab:
            if len(cand) < 2 and cand not in ("{", "}", ";"):
                continue
            cand_low = cand.lower()
            if pref_low and pref_low not in cand_low:
                continue

            tg_count = m["trigrams"].get(f"{prev2}|||{prev1}|||{cand}", 0) if prev2 and prev1 else 0
            bg_count = m["bigrams"].get(f"{prev1}|||{cand}", 0) if prev1 else 0
            ug_count = m["unigrams"].get(cand, 0)

            for fm in active_fm_list:
                if prev2 and prev1:
                    tg_count += fm["trigrams"].get(f"{prev2}|||{prev1}|||{cand}", 0) * 2
                if prev1:
                    bg_count += fm["bigrams"].get(f"{prev1}|||{cand}", 0) * 2
                ug_count += fm["unigrams"].get(cand, 0) * 2

            p_tg = min(1.0, tg_count / 3.0)
            p_bg = min(1.0, bg_count / 5.0)
            p_ug = min(1.0, (ug_count / total) * 25.0)
            p_pref = 1.0 if (pref_low and cand_low.startswith(pref_low)) else (0.35 if pref_low else 0.5)

            z = (
                self.weights[0] * p_tg
                + self.weights[1] * p_bg
                + self.weights[2] * p_ug
                + self.weights[3] * p_pref
                + self.bias
            )
            prob = self._sigmoid(z)
            scored.append((prob, cand))

        scored.sort(key=lambda x: (-x[0], len(x[1])))
        return [c for _, c in scored[:limit]]

    def detect_anomalies(self, lang, text, active_packages=None, file_path=None, editor_key=None, debounce_ms=0):
        lang_norm = (lang or "plain").lower()
        if not text or not text.strip():
            if editor_key is not None:
                self.cache_editor_errors(editor_key, [], lang=lang_norm, file_path=file_path, text="")
            return []

        if self.is_large_text(text):
            if editor_key is not None:
                self.cache_editor_errors(editor_key, [], lang=lang_norm, file_path=file_path, text=text)
            return []

        prev = self.get_editor_state(editor_key) if editor_key is not None else None
        text_hash = compute_text_hash(text)
        now_ms = time.monotonic() * 1000.0

        if (
            active_packages is None
            and prev is not None
            and not prev.get("large_file")
            and prev.get("text_hash") == text_hash
            and prev.get("lang") == lang_norm
            and prev.get("file_path") == file_path
        ):
            return list(prev.get("cached_errors") or [])

        if (
            active_packages is None
            and debounce_ms > 0
            and prev is not None
            and prev.get("last_eval_ts", 0.0) > 0.0
            and (now_ms - prev["last_eval_ts"]) < debounce_ms
            and prev.get("lang") == lang_norm
            and prev.get("file_path") == file_path
        ):
            return list(prev.get("cached_errors") or [])

        packages = (
            active_packages
            if active_packages is not None
            else self.detect_active_error_packages(text, lang_norm, file_path=file_path, editor_key=editor_key)
        )
        if not packages:
            if editor_key is not None:
                self.cache_editor_errors(editor_key, [], lang=lang_norm, file_path=file_path, text=text)
            return []

        anomalies = []
        for line_no, line in enumerate(text.splitlines(), 1):
            s = line.strip()
            if not s or s.startswith(("//", "#", "/*", "*", "<!--")):
                continue
            if any(p in packages for p in ("php", "javascript", "cpp")):
                if re.search(r"(;;|===\s*;)", s) and "for" not in s:
                    anomalies.append((line_no, f"Neural Anomaly: unusual token sequence in '{s[:40]}'"))
            if "php" in packages and "<?php" in s and "?>" in s:
                inner = s.split("<?php", 1)[1].split("?>", 1)[0].strip()
                if inner and not inner.startswith(("#", "//", "/*")):
                    if not inner.endswith((";", "{", "}", ":")):
                        anomalies.append((line_no, "Neural Anomaly: inline PHP statement likely missing ';' before '?>'"))

        if editor_key is not None:
            self.cache_editor_errors(editor_key, anomalies, lang=lang_norm, file_path=file_path, text=text)
        return anomalies