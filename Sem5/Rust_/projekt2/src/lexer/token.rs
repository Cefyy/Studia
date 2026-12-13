use crate::errors::Span;

#[derive(Debug, Clone, PartialEq)]
pub struct Token {
    pub kind: TokenKind,
    pub span: Span,
}

impl Token {
    pub fn new(kind: TokenKind, span: Span) -> Self {
        Self { kind, span }
    }
}

#[derive(PartialEq, Debug, Clone)]
pub enum TokenKind {
    Number(f64),
    QuotedWord(String),
    Variable(String),
    Word(String),
    LBracket,
    RBracket,
    LParen,
    RParen,
    Minus,
    UnaryMinus,
    Mult,
    Div,
    Lt,
    Newline,
    Eof,
}
