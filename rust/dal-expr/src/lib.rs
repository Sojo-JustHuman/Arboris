//! Dal sınır ifade dili — Rust sürümü.
//!
//! Referans: `src/dal/core/expr.py`. Davranış birebir aynı olmalı; doğruluk
//! `tests/vectors.json` içindeki uyum vektörleriyle ölçülür (`cargo test`).
//!
//! Durum:
//! - [x] Simgeleyici (lexer) — tamam, örnek olarak yazıldı.
//! - [ ] Ayrıştırıcı (parser) — `Parser` içindeki `todo` yorumlarına bakın.
//! - [ ] Değerlendirici (evaluator) — `eval_node`.
//! - [ ] Kanonik gösterim — `render`.
//!
//! Kurallar (Python ile aynı):
//! - Örtük tür dönüşümü yok: `1 == true` yanlıştır, `"a" < "b"` hatadır.
//! - Tam sayı + tam sayı tam sayı kalır; `/` her zaman ondalık döndürür.
//! - Sınırlar: kaynak ≤ 512 karakter, ≤ 128 düğüm, ≤ 32 derinlik.

use std::fmt;

pub const MAX_SOURCE_LEN: usize = 512;
pub const MAX_NODES: usize = 128;
pub const MAX_DEPTH: usize = 32;

// ------------------------------------------------------------------ değerler

#[derive(Debug, Clone, PartialEq)]
pub enum Value {
    Int(i64),
    Float(f64),
    Bool(bool),
    Str(String),
}

#[derive(Debug, Clone, PartialEq)]
pub struct ExprError(pub String);

#[derive(Debug, Clone, PartialEq)]
pub struct EvalError(pub String);

impl fmt::Display for ExprError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "ifade hatası: {}", self.0)
    }
}

impl fmt::Display for EvalError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "değerlendirme hatası: {}", self.0)
    }
}

// ----------------------------------------------------------------------- AST

#[derive(Debug, Clone, PartialEq)]
pub enum Node {
    Num(Value), // Int ya da Float
    Str(String),
    Bool(bool),
    Var(Vec<String>),
    Neg(Box<Node>),
    Bin(char, Box<Node>, Box<Node>),   // + - * /
    Cmp(String, Box<Node>, Box<Node>), // == != < <= > >=
    And(Box<Node>, Box<Node>),
    Or(Box<Node>, Box<Node>),
    Not(Box<Node>),
    InRange(Box<Node>, Box<Node>, Box<Node>),
    InSet(Box<Node>, Vec<Node>), // elemanlar yalnızca sabit
    Call(String, Vec<Node>),     // abs, min, max
}

// --------------------------------------------------------------- simgeleyici

#[derive(Debug, Clone, PartialEq)]
pub enum Tok {
    Num(String),
    Str(String), // tırnaklar dahil değil
    Name(String),
    Kw(String), // and or not in true false
    Op(String), // ≠ ≤ ≥ → != <= >= olarak normalize edilir
    End,
}

#[derive(Debug, Clone, PartialEq)]
pub struct Token {
    pub tok: Tok,
    pub pos: usize, // karakter konumu (bayt değil), Python ile aynı
}

const KEYWORDS: [&str; 6] = ["and", "or", "not", "in", "true", "false"];

pub fn tokenize(source: &str) -> Result<Vec<Token>, ExprError> {
    let chars: Vec<char> = source.chars().collect();
    let mut out = Vec::new();
    let mut i = 0;
    while i < chars.len() {
        let c = chars[i];
        let start = i;
        if c.is_whitespace() {
            i += 1;
            continue;
        }
        if c.is_ascii_digit() {
            while i < chars.len() && chars[i].is_ascii_digit() {
                i += 1;
            }
            if i + 1 < chars.len() && chars[i] == '.' && chars[i + 1].is_ascii_digit() {
                i += 1;
                while i < chars.len() && chars[i].is_ascii_digit() {
                    i += 1;
                }
            }
            if i < chars.len() && (chars[i] == 'e' || chars[i] == 'E') {
                let mut j = i + 1;
                if j < chars.len() && (chars[j] == '+' || chars[j] == '-') {
                    j += 1;
                }
                if j < chars.len() && chars[j].is_ascii_digit() {
                    while j < chars.len() && chars[j].is_ascii_digit() {
                        j += 1;
                    }
                    i = j;
                }
            }
            out.push(Token {
                tok: Tok::Num(chars[start..i].iter().collect()),
                pos: start,
            });
            continue;
        }
        if c == '"' || c == '\'' {
            let mut j = i + 1;
            while j < chars.len() && chars[j] != c && chars[j] != '\\' && chars[j] != '\n' {
                j += 1;
            }
            if j >= chars.len() || chars[j] != c {
                return Err(ExprError(format!(
                    "{start}. karakterde tanınmayan simge: {c:?}"
                )));
            }
            out.push(Token {
                tok: Tok::Str(chars[i + 1..j].iter().collect()),
                pos: start,
            });
            i = j + 1;
            continue;
        }
        if c.is_alphabetic() || c == '_' {
            while i < chars.len() && (chars[i].is_alphanumeric() || chars[i] == '_') {
                i += 1;
            }
            let word: String = chars[start..i].iter().collect();
            let tok = if KEYWORDS.contains(&word.as_str()) {
                Tok::Kw(word)
            } else {
                Tok::Name(word)
            };
            out.push(Token { tok, pos: start });
            continue;
        }
        let two: String = chars[i..(i + 2).min(chars.len())].iter().collect();
        if ["==", "!=", "<=", ">="].contains(&two.as_str()) {
            out.push(Token {
                tok: Tok::Op(two),
                pos: start,
            });
            i += 2;
            continue;
        }
        let op = match c {
            '≠' => "!=".to_string(),
            '≤' => "<=".to_string(),
            '≥' => ">=".to_string(),
            '<' | '>' | '+' | '-' | '*' | '/' | '(' | ')' | '[' | ']' | '{' | '}' | ',' | '.' => {
                c.to_string()
            }
            _ => {
                return Err(ExprError(format!(
                    "{start}. karakterde tanınmayan simge: {c:?}"
                )))
            }
        };
        out.push(Token {
            tok: Tok::Op(op),
            pos: start,
        });
        i += 1;
    }
    out.push(Token {
        tok: Tok::End,
        pos: chars.len(),
    });
    Ok(out)
}

// ---------------------------------------------------------------- ayrıştırıcı

/// Dilbilgisi (Python'daki `_Parser` ile aynı):
///
/// ```text
/// or_expr    := and_expr ("or" and_expr)*
/// and_expr   := not_expr ("and" not_expr)*
/// not_expr   := "not" not_expr | comparison
/// comparison := arith (CMP arith | "in" ("[" arith "," arith "]" | "{" literal ("," literal)* "}"))?
/// arith      := term (("+" | "-") term)*
/// term       := unary (("*" | "/") unary)*
/// unary      := "-" unary | primary
/// primary    := NUM | STR | "true" | "false" | "(" or_expr ")"
///             | NAME "(" arith ("," arith)* ")"      (yalnızca abs/min/max)
///             | NAME ("." NAME)*
/// ```
///
/// Düğüm sayacı her düğüm oluşturulduğunda artar (`MAX_NODES`); derinlik sayacı
/// `or_expr`, `arith`, tekli `-` ve `not` girişlerinde artar (`MAX_DEPTH`).
/// Zincirleme karşılaştırma (`x < y < z`) hatadır.
pub struct Parser {
    toks: Vec<Token>,
    i: usize,
    nodes: usize,
    depth: usize,
}

impl Parser {
    pub fn new(source: &str) -> Result<Self, ExprError> {
        Ok(Parser {
            toks: tokenize(source)?,
            i: 0,
            nodes: 0,
            depth: 0,
        })
    }

    pub fn parse(&mut self) -> Result<Node, ExprError> {
        // todo: or_expr'i çağır, sonra End bekle. Python: _Parser.parse
        let _ = (&self.toks, self.i, self.nodes, self.depth);
        Err(ExprError("ayrıştırıcı henüz yazılmadı".into()))
    }
}

// --------------------------------------------------------------- genel API

#[derive(Debug, Clone)]
pub struct Expr {
    pub source: String,
    pub ast: Node,
    pub node_count: usize,
}

pub fn compile(source: &str) -> Result<Expr, ExprError> {
    if source.chars().count() > MAX_SOURCE_LEN {
        return Err(ExprError(format!(
            "ifade çok uzun (en fazla {MAX_SOURCE_LEN} karakter)"
        )));
    }
    if source.trim().is_empty() {
        return Err(ExprError("boş ifade".into()));
    }
    let mut p = Parser::new(source)?;
    let ast = p.parse()?;
    Ok(Expr {
        source: source.to_string(),
        ast,
        node_count: p.nodes,
    })
}

impl Expr {
    /// Bağlam: JSON nesnesi. Noktalı yol iç içe nesnelerde aranır.
    pub fn evaluate(&self, ctx: &serde_json::Value) -> Result<Value, EvalError> {
        eval_node(&self.ast, ctx)
    }

    /// Python'daki `Expr.canonical` ile karakteri karakterine aynı olmalı.
    pub fn canonical(&self) -> String {
        render(&self.ast)
    }
}

fn eval_node(_node: &Node, _ctx: &serde_json::Value) -> Result<Value, EvalError> {
    // todo: Python _eval ile aynı kurallar. Önce Num/Str/Bool/Var, sonra Bin, Cmp...
    Err(EvalError("değerlendirici henüz yazılmadı".into()))
}

fn render(_node: &Node) -> String {
    // todo: Python _render. Dikkat: Python repr(2.0) == "2.0", repr(1e20) == "1e+20".
    String::new()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn lexer_handles_unicode_and_numbers() {
        let toks = tokenize("a ≥ 4.5e2 and b ≠ \"x\"").unwrap();
        let kinds: Vec<Tok> = toks.into_iter().map(|t| t.tok).collect();
        assert_eq!(
            kinds,
            vec![
                Tok::Name("a".into()),
                Tok::Op(">=".into()),
                Tok::Num("4.5e2".into()),
                Tok::Kw("and".into()),
                Tok::Name("b".into()),
                Tok::Op("!=".into()),
                Tok::Str("x".into()),
                Tok::End,
            ]
        );
    }

    #[test]
    fn lexer_rejects_unknown_symbols() {
        assert!(tokenize("a ; b").is_err());
        assert!(tokenize("x[0]").is_ok()); // köşeli parantez simgedir; reddi ayrıştırıcının işi
    }
}
