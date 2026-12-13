use thiserror::Error;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Span {
    pub line: usize,
    pub column: usize,
}
impl Span {
    pub fn new(line: usize, column: usize) -> Self {
        Self { line, column }
    }
}
impl std::fmt::Display for Span {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "{}:{}", self.line, self.column)
    }
}

#[derive(Debug,Error)]
pub enum LogoError {
    #[error("Lexing error in {span}: {message}")]
    Lex {span: Span,message: String},
    #[error("Parsing error in {span}: {message}")]
    Parse {span: Span,message: String},
    #[error("Logo error in {span}: {message}")]
    Runtime {span: Span,message: String},
    #[error("Division by zero in {span}: {message}")]
    DivisionByZero {span: Span,message: String},
    #[error("I/O Error: {0}")]
    Io(#[from] std::io::Error),
        
}