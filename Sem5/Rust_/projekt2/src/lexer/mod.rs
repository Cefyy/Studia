pub mod token;
pub use token::{Token, TokenKind};

use crate::errors::{LogoError, Span};

pub struct Lexer {
    chars: Vec<char>,
    pos: usize,
    line: usize,
    column: usize,
}

impl Lexer {
    pub fn new(input: &str) -> Self {
        Self {
            chars: input.chars().collect(),
            pos: 0,
            line: 1,
            column: 1,
        }
    }

    pub fn peek(&self) -> Option<char> {
        self.chars.get(self.pos).copied()
    }

    pub fn advance(&mut self) -> Option<char> {
        let ch = self.chars.get(self.pos).copied()?;
        if ch == '\n' {
            self.column = 1;
            self.line += 1;
        } else {
            self.column += 1;
        }
        self.pos += 1;
        Some(ch)
    }

    pub fn current_span(&self) -> Span {
        Span::new(self.line, self.column)
    }

    fn is_quoted_word_delimiter(ch: char) -> bool {
        ch.is_whitespace() || matches!(ch, '[' | ']' | '(' | ')' | ';')
    }

    fn is_word_delimiter(ch: char) -> bool {
        Self::is_quoted_word_delimiter(ch) || matches!(ch, '-' | '*' | '/' | '<')
    }

    fn lex_number(&mut self) -> Result<Token, LogoError> {
        let span = self.current_span();
        let mut raw = String::new();
        let mut has_dot = false;

        while let Some(ch) = self.peek() {
            if ch.is_ascii_digit() {
                raw.push(ch);
                self.advance();
            } else if ch == '.' && !has_dot {
                has_dot = true;
                raw.push(ch);
                self.advance();
            } else {
                break;
            }
        }

        let value = raw.parse::<f64>().map_err(|_| LogoError::Lex {
            span,
            message: format!("Invalid number literal '{raw}'"),
        })?;
        Ok(Token::new(TokenKind::Number(value), span))
    }

    fn lex_quoted_word(&mut self) -> Result<Token, LogoError> {
        let span = self.current_span();
        self.advance(); // consume opening '"'
        let mut word = String::new();

        while let Some(ch) = self.peek() {
            if Self::is_quoted_word_delimiter(ch) {
                break;
            }
            word.push(ch);
            self.advance();
        }

        Ok(Token::new(TokenKind::QuotedWord(word), span))
    }

    fn lex_variable(&mut self) -> Result<Token, LogoError> {
        let span = self.current_span();
        self.advance(); // consume ':'
        let mut name = String::new();

        while let Some(ch) = self.peek() {
            if Self::is_word_delimiter(ch) || matches!(ch, ':' | '"') {
                break;
            }
            name.push(ch);
            self.advance();
        }

        if name.is_empty() {
            return Err(LogoError::Lex {
                span,
                message: "Expected variable name after ':'".to_string(),
            });
        }

        Ok(Token::new(TokenKind::Variable(name.to_lowercase()), span))
    }

    fn lex_word(&mut self) -> Result<Token, LogoError> {
        let span = self.current_span();
        let mut word = String::new();

        while let Some(ch) = self.peek() {
            if Self::is_word_delimiter(ch) || ch == '"' {
                break;
            }
            word.push(ch);
            self.advance();
        }

        Ok(Token::new(TokenKind::Word(word), span))
    }

    pub fn tokenize(&mut self) -> Result<Vec<Token>, LogoError> {
        let mut tokens = Vec::new();
        let mut preceded_by_space = true;

        while let Some(ch) = self.peek() {
            let span = self.current_span();
            let tkn = match ch {
                ' ' | '\t' | '\r' => {
                    self.advance();
                    preceded_by_space = true;
                    continue;
                }
                '\n' => {
                    self.advance();
                    preceded_by_space = true;
                    tokens.push(Token::new(TokenKind::Newline, span));
                    continue;
                }
                ';' => {
                    while let Some(c) = self.peek() {
                        if c == '\n' {
                            break;
                        }
                        self.advance();
                    }
                    continue;
                }
                '"' => self.lex_quoted_word(),
                ':' => self.lex_variable(),
                '0'..='9' => self.lex_number(),
                'a'..='z' | 'A'..='Z' | '_' | '?' => self.lex_word(),
                '(' => {
                    self.advance();
                    Ok(Token::new(TokenKind::LParen, span))
                }
                ')' => {
                    self.advance();
                    Ok(Token::new(TokenKind::RParen, span))
                }
                '[' => {
                    self.advance();
                    Ok(Token::new(TokenKind::LBracket, span))
                }
                ']' => {
                    self.advance();
                    Ok(Token::new(TokenKind::RBracket, span))
                }
                '-' => {
                    self.advance();
                    let attached_to_right = self.peek().is_some_and(|c| {
                        !matches!(c, ' ' | '\t' | '\r' | '\n' | ')' | ']' | ';')
                    });
                    if preceded_by_space && attached_to_right {
                        Ok(Token::new(TokenKind::UnaryMinus, span))
                    } else {
                        Ok(Token::new(TokenKind::Minus, span))
                    }
                }
                '*' => {
                    self.advance();
                    Ok(Token::new(TokenKind::Mult, span))
                }
                '/' => {
                    self.advance();
                    Ok(Token::new(TokenKind::Div, span))
                }
                '<' => {
                    self.advance();
                    Ok(Token::new(TokenKind::Lt, span))
                }
                _ => Err(LogoError::Lex {
                    span,
                    message: format!("Unexpected character '{ch}'"),
                }),
            }?;
            preceded_by_space = false;
            tokens.push(tkn);
        }

        tokens.push(Token::new(TokenKind::Eof, self.current_span()));
        Ok(tokens)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn kinds(input: &str) -> Vec<TokenKind> {
        Lexer::new(input)
            .tokenize()
            .expect("expected valid tokens")
            .into_iter()
            .map(|t| t.kind)
            .collect()
    }

    #[test]
    fn lex_operators_without_spaces() {
        assert_eq!(
            kinds("forward :size*2/3"),
            vec![
                TokenKind::Word("forward".to_string()),
                TokenKind::Variable("size".to_string()),
                TokenKind::Mult,
                TokenKind::Number(2.0),
                TokenKind::Div,
                TokenKind::Number(3.0),
                TokenKind::Eof,
            ]
        );
    }

    #[test]
    fn lex_fern_snippet_and_unary_minus() {
        assert_eq!(
            kinds("fern :size * 0.5 :sign * -1\nfern :size - 1 :sign"),
            vec![
                TokenKind::Word("fern".to_string()),
                TokenKind::Variable("size".to_string()),
                TokenKind::Mult,
                TokenKind::Number(0.5),
                TokenKind::Variable("sign".to_string()),
                TokenKind::Mult,
                TokenKind::UnaryMinus,
                TokenKind::Number(1.0),
                TokenKind::Newline,
                TokenKind::Word("fern".to_string()),
                TokenKind::Variable("size".to_string()),
                TokenKind::Minus,
                TokenKind::Number(1.0),
                TokenKind::Variable("sign".to_string()),
                TokenKind::Eof,
            ]
        );
    }

    #[test]
    fn lex_choices_and_slot_token() {
        assert_eq!(
            kinds("foreach first :menu [(choices butfirst :menu sentence :sofar ?)]"),
            vec![
                TokenKind::Word("foreach".to_string()),
                TokenKind::Word("first".to_string()),
                TokenKind::Variable("menu".to_string()),
                TokenKind::LBracket,
                TokenKind::LParen,
                TokenKind::Word("choices".to_string()),
                TokenKind::Word("butfirst".to_string()),
                TokenKind::Variable("menu".to_string()),
                TokenKind::Word("sentence".to_string()),
                TokenKind::Variable("sofar".to_string()),
                TokenKind::Word("?".to_string()),
                TokenKind::RParen,
                TokenKind::RBracket,
                TokenKind::Eof,
            ]
        );
    }

    #[test]
    fn lex_spans_across_lines() {
        let tokens = Lexer::new("fd 10\n  rt 90").tokenize().unwrap();
        assert_eq!(tokens[0], Token::new(TokenKind::Word("fd".into()), Span::new(1, 1)));
        assert_eq!(tokens[1], Token::new(TokenKind::Number(10.0), Span::new(1, 4)));
        assert_eq!(tokens[2], Token::new(TokenKind::Newline, Span::new(1, 6)));
        assert_eq!(tokens[3], Token::new(TokenKind::Word("rt".into()), Span::new(2, 3)));
        assert_eq!(tokens[4], Token::new(TokenKind::Number(90.0), Span::new(2, 6)));
    }

    #[test]
    fn lex_errors() {
        for bad in [":", "$"] {
            assert!(
                matches!(Lexer::new(bad).tokenize(), Err(LogoError::Lex { .. })),
                "expected Lex error for input: {bad}"
            );
        }
    }
}
