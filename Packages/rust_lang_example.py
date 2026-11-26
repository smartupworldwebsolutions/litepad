def register(api):
    """Example plugin teaching LitePad's neural engine Rust."""
    api.neural.register_language(
        "rust",
        [".rs"],
        [
            "fn main() {", "let mut ", "println!(", "match ", "struct ",
            "impl ", "pub fn ", "use std::", "Result<", "Option<", "Some(", "None"
        ],
        {"fn": ["let mut ", "println!(", "return "]}
    )
