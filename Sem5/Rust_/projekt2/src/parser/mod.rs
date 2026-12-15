pub mod arities;

use std::collections::HashMap;

use crate::ast::{BinaryOp, Expr, ExprKind, ListItem, OptionalParam, ProcDef, Program, UnaryOp};
use crate::errors::{LogoError, Span};
use crate::lexer::{Token, TokenKind};

pub struct Parser {
    tokens: Vec<Token>,
    pos: usize,
    arities: HashMap<String, usize>,
}

impl Parser {
    pub fn new(tokens: Vec<Token>) -> Self {
        Self {
            tokens,
            pos: 0,
            arities: arities::default_arities(),
        }
    }

    pub fn with_arities(tokens: Vec<Token>, arities: HashMap<String, usize>) -> Self {
        Self {
            tokens,
            pos: 0,
            arities,
        }
    }

    pub fn arities(&self) -> &HashMap<String, usize> {
        &self.arities
    }


    pub fn flatten_list_items(items: &[ListItem], fallback_span: Span) -> Vec<Token> {
        let mut out = Vec::new();
        Self::push_list_items(items, &mut out);
        let eof_span = out.last().map(|t| t.span).unwrap_or(fallback_span);
        out.push(Token::new(TokenKind::Eof, eof_span));
        out
    }

    fn push_list_items(items: &[ListItem], out: &mut Vec<Token>) {
        for item in items {
            match item {
                ListItem::Token(tok) => out.push(tok.clone()),
                ListItem::List(nested, span) => {
                    out.push(Token::new(TokenKind::LBracket, *span));
                    Self::push_list_items(nested, out);
                    out.push(Token::new(TokenKind::RBracket, *span));
                }
            }
        }
    }

    fn peek(&self) -> &Token {
        self.tokens
            .get(self.pos)
            .unwrap_or_else(|| self.tokens.last().expect("tokens must end with Eof"))
    }

    fn advance(&mut self) -> &Token {
        let idx = self.pos;
        if self.pos + 1 < self.tokens.len() {
            self.pos += 1;
        }
        &self.tokens[idx]
    }

    fn skip_newlines(&mut self) {
        while matches!(self.peek().kind, TokenKind::Newline) {
            self.advance();
        }
    }

    fn is_eof(&self) -> bool {
        matches!(self.peek().kind, TokenKind::Eof)
    }

    fn current_span(&self) -> Span {
        self.peek().span
    }

    fn is_word_ci(token: &Token, keyword: &str) -> bool {
        matches!(&token.kind, TokenKind::Word(w) if w.eq_ignore_ascii_case(keyword))
    }

    fn binary_op_and_prec(kind: &TokenKind) -> Option<(BinaryOp, u8)> {
        match kind {
            TokenKind::Lt => Some((BinaryOp::Lt, 1)),
            TokenKind::Minus => Some((BinaryOp::Sub, 2)),
            TokenKind::Mult => Some((BinaryOp::Mul, 3)),
            TokenKind::Div => Some((BinaryOp::Div, 3)),
            _ => None,
        }
    }


    fn collect_proc_arities(&mut self) {
        let mut i = 0;
        let mut bracket_depth: usize = 0;
        let mut in_proc = false;

        while i < self.tokens.len() {
            match &self.tokens[i].kind {
                TokenKind::LBracket => {
                    bracket_depth += 1;
                    i += 1;
                }
                TokenKind::RBracket => {
                    bracket_depth = bracket_depth.saturating_sub(1);
                    i += 1;
                }
                TokenKind::Word(w)
                    if bracket_depth == 0 && !in_proc && w.eq_ignore_ascii_case("to") =>
                {
                    i += 1;
                    if let Some(Token {
                        kind: TokenKind::Word(proc_name),
                        ..
                    }) = self.tokens.get(i)
                    {
                        let name = proc_name.to_lowercase();
                        i += 1;
                        let mut arity = 0usize;

                        while let Some(tok) = self.tokens.get(i) {
                            match &tok.kind {
                                TokenKind::Newline | TokenKind::Eof => break,
                                TokenKind::Variable(_) => {
                                    arity += 1;
                                    i += 1;
                                }
                                TokenKind::LBracket => {
                                    let mut depth = 1usize;
                                    i += 1;
                                    while i < self.tokens.len() && depth > 0 {
                                        match self.tokens[i].kind {
                                            TokenKind::LBracket => depth += 1,
                                            TokenKind::RBracket => depth -= 1,
                                            _ => {}
                                        }
                                        i += 1;
                                    }
                                }
                                _ => i += 1,
                            }
                        }

                        self.arities.insert(name, arity);
                        in_proc = true;
                    }
                }
                TokenKind::Word(w)
                    if bracket_depth == 0 && in_proc && w.eq_ignore_ascii_case("end") =>
                {
                    in_proc = false;
                    i += 1;
                }
                _ => i += 1,
            }
        }
    }

    pub fn parse_program(&mut self) -> Result<Program, LogoError> {
        self.collect_proc_arities();
        let mut procedures = Vec::new();
        let mut expressions = Vec::new();

        loop {
            self.skip_newlines();
            if self.is_eof() {
                break;
            }
            if Self::is_word_ci(self.peek(), "to") {
                procedures.push(self.parse_proc_def()?);
            } else {
                expressions.push(self.parse_expr()?);
            }
        }

        Ok(Program {
            procedures,
            expressions,
        })
    }

    pub fn parse_expressions(&mut self) -> Result<Vec<Expr>, LogoError> {
        let mut expressions = Vec::new();
        loop {
            self.skip_newlines();
            if self.is_eof() {
                break;
            }
            expressions.push(self.parse_expr()?);
        }
        Ok(expressions)
    }

    fn parse_proc_def(&mut self) -> Result<ProcDef, LogoError> {
        let span = self.current_span();
        self.advance(); // consume 'to'

        let name = match &self.peek().kind {
            TokenKind::Word(w) => {
                let name = w.to_lowercase();
                self.advance();
                name
            }
            other => {
                return Err(LogoError::Parse {
                    span: self.current_span(),
                    message: format!("Expected procedure name after 'to', found {other:?}"),
                });
            }
        };

        let mut params = Vec::new();
        let mut optional_params = Vec::new();
        loop {
            match &self.peek().kind {
                TokenKind::Newline | TokenKind::Eof => break,
                TokenKind::Variable(v) => {
                    params.push(v.clone());
                    self.advance();
                }
                TokenKind::LBracket => {
                    let opt_span = self.current_span();
                    let items = self.parse_list()?;
                    let opt_name = match items.first() {
                        Some(ListItem::Token(Token {
                            kind: TokenKind::Variable(v),
                            ..
                        })) => v.clone(),
                        _ => {
                            return Err(LogoError::Parse {
                                span: opt_span,
                                message: format!(
                                    "Expected ':param default' in optional parameter of procedure '{name}'"
                                ),
                            });
                        }
                    };
                    let default_tokens = Self::flatten_list_items(&items[1..], opt_span);
                    let mut sub_parser = Self::with_arities(default_tokens, self.arities.clone());
                    let default_exprs = sub_parser.parse_expressions()?;
                    if default_exprs.len() != 1 {
                        return Err(LogoError::Parse {
                            span: opt_span,
                            message: format!(
                                "Expected single default expression for optional parameter ':{opt_name}'"
                            ),
                        });
                    }
                    optional_params.push(OptionalParam {
                        name: opt_name,
                        default_expr: default_exprs.into_iter().next().unwrap(),
                    });
                }
                other => {
                    return Err(LogoError::Parse {
                        span: self.current_span(),
                        message: format!(
                            "Unexpected token {other:?} in header of procedure '{name}'"
                        ),
                    });
                }
            }
        }

        if matches!(self.peek().kind, TokenKind::Newline) {
            self.advance();
        }

        let mut body = Vec::new();
        loop {
            self.skip_newlines();
            if self.is_eof() {
                return Err(LogoError::Parse {
                    span,
                    message: format!("Unterminated procedure '{name}': expected 'end'"),
                });
            }
            if Self::is_word_ci(self.peek(), "end") {
                self.advance();
                break;
            }
            body.push(self.parse_expr()?);
        }

        Ok(ProcDef {
            name,
            params,
            optional_params,
            body,
            span,
        })
    }

    fn parse_expr(&mut self) -> Result<Expr, LogoError> {
        self.parse_binary(1)
    }

    fn parse_binary(&mut self, min_prec: u8) -> Result<Expr, LogoError> {
        let mut left = self.parse_primary()?;

        while let Some((op, prec)) = Self::binary_op_and_prec(&self.peek().kind) {
            if prec < min_prec {
                break;
            }
            self.advance();
            let right = self.parse_binary(prec + 1)?;
            let span = left.span;
            left = Expr {
                kind: ExprKind::BinaryOp {
                    op,
                    left: Box::new(left),
                    right: Box::new(right),
                },
                span,
            };
        }

        Ok(left)
    }

    fn parse_primary(&mut self) -> Result<Expr, LogoError> {
        let span = self.current_span();
        match self.peek().kind.clone() {
            TokenKind::Number(n) => {
                self.advance();
                Ok(Expr {
                    kind: ExprKind::Number(n),
                    span,
                })
            }
            TokenKind::QuotedWord(s) => {
                self.advance();
                Ok(Expr {
                    kind: ExprKind::Word(s),
                    span,
                })
            }
            TokenKind::Variable(v) => {
                self.advance();
                Ok(Expr {
                    kind: ExprKind::Variable(v),
                    span,
                })
            }
            TokenKind::Minus | TokenKind::UnaryMinus => {
                self.advance();
                let operand = self.parse_primary()?;
                Ok(Expr {
                    kind: ExprKind::UnaryOp {
                        op: UnaryOp::Neg,
                        operand: Box::new(operand),
                    },
                    span,
                })
            }
            TokenKind::LBracket => {
                let items = self.parse_list()?;
                Ok(Expr {
                    kind: ExprKind::List(items),
                    span,
                })
            }
            TokenKind::LParen => {
                self.advance(); 


                let is_variadic_call = matches!(
                    &self.peek().kind,
                    TokenKind::Word(w) if self.arities.contains_key(&w.to_lowercase())
                );

                if is_variadic_call {
                    let call_span = self.current_span();
                    let name = match self.advance().kind.clone() {
                        TokenKind::Word(w) => w.to_lowercase(),
                        _ => unreachable!(),
                    };
                    let mut args = Vec::new();
                    while !matches!(self.peek().kind, TokenKind::RParen | TokenKind::Eof) {
                        args.push(self.parse_expr()?);
                    }
                    if !matches!(self.peek().kind, TokenKind::RParen) {
                        return Err(LogoError::Parse {
                            span,
                            message: "Unterminated '(' in parenthesized call".to_string(),
                        });
                    }
                    self.advance(); 
                    Ok(Expr {
                        kind: ExprKind::Call { name, args },
                        span: call_span,
                    })
                } else {
                    let expr = self.parse_expr()?;
                    if !matches!(self.peek().kind, TokenKind::RParen) {
                        return Err(LogoError::Parse {
                            span,
                            message: format!(
                                "Expected ')' to close '(', found {:?}",
                                self.peek().kind
                            ),
                        });
                    }
                    self.advance(); 
                    Ok(expr)
                }
            }
            TokenKind::Word(w) => {
                let name = w.to_lowercase();
                let arity = match self.arities.get(&name).copied() {
                    Some(a) => a,
                    None => {
                        return Err(LogoError::Parse {
                            span,
                            message: format!("Unknown procedure or command '{w}'"),
                        });
                    }
                };
                self.advance();

                let mut args = Vec::with_capacity(arity);
                for _ in 0..arity {
                    args.push(self.parse_expr()?);
                }

                Ok(Expr {
                    kind: ExprKind::Call { name, args },
                    span,
                })
            }
            other => Err(LogoError::Parse {
                span,
                message: format!("Unexpected token {other:?}"),
            }),
        }
    }

    fn parse_list(&mut self) -> Result<Vec<ListItem>, LogoError> {
        let start_span = self.current_span();
        self.advance(); // consume '['
        let mut items = Vec::new();

        loop {
            match self.peek().kind {
                TokenKind::Eof => {
                    return Err(LogoError::Parse {
                        span: start_span,
                        message: "Unterminated list '['".to_string(),
                    });
                }
                TokenKind::RBracket => {
                    self.advance();
                    break;
                }
                TokenKind::Newline => {
                    self.advance();
                }
                TokenKind::LBracket => {
                    let nested_span = self.current_span();
                    let nested = self.parse_list()?;
                    items.push(ListItem::List(nested, nested_span));
                }
                _ => {
                    let tok = self.advance().clone();
                    items.push(ListItem::Token(tok));
                }
            }
        }

        Ok(items)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::lexer::Lexer;

    fn parse(src: &str) -> Result<Program, LogoError> {
        let tokens = Lexer::new(src).tokenize()?;
        Parser::new(tokens).parse_program()
    }

    #[test]
    fn parse_jslogo_tree() {
        let src = r#"
to tree :size
   if :size < 5 [forward :size back :size stop]
   forward :size/3
   left 30 tree :size*2/3 right 30
   forward :size/6
   right 25 tree :size/2 left 25
   forward :size/3
   right 25 tree :size/2 left 25
   forward :size/6
   back :size
end
clearscreen
tree 150
"#;
        let program = parse(src).expect("tree program should parse");
        assert_eq!(program.procedures.len(), 1);
        assert_eq!(program.procedures[0].name, "tree");
        assert_eq!(program.procedures[0].params, vec!["size"]);
        assert_eq!(program.expressions.len(), 2);
    }

    #[test]
    fn parse_jslogo_fern() {
        let src = r#"
to fern :size :sign
  if :size < 1 [ stop ]
  fd :size
  rt 70 * :sign fern :size * 0.5 :sign * -1 lt 70 * :sign
  fd :size
  lt 70 * :sign fern :size * 0.5 :sign rt 70 * :sign
  rt 7 * :sign fern :size - 1 :sign lt 7 * :sign
  bk :size * 2
end
window clearscreen pu bk 150 pd
fern 25 1
"#;
        let program = parse(src).expect("fern program should parse");
        assert_eq!(program.procedures.len(), 1);
        assert_eq!(program.procedures[0].name, "fern");
        assert_eq!(program.procedures[0].params, vec!["size", "sign"]);
        assert_eq!(program.expressions.len(), 6);
    }

    #[test]
    fn parse_jslogo_choices_with_optional_param() {
        let src = r#"
to choices :menu [:sofar []]
if emptyp :menu [print :sofar stop]
foreach first :menu [(choices butfirst :menu sentence :sofar ?)]
end
choices [[small medium large] [cone cup]]
"#;
        let tokens = Lexer::new(src).tokenize().unwrap();
        let mut parser = Parser::new(tokens);
        let program = parser.parse_program().expect("choices should parse");
        assert_eq!(program.procedures.len(), 1);
        assert_eq!(program.procedures[0].params, vec!["menu"]);
        assert_eq!(program.procedures[0].optional_params.len(), 1);
        assert_eq!(program.procedures[0].optional_params[0].name, "sofar");
        assert_eq!(parser.arities().get("choices"), Some(&1));
    }

    #[test]
    fn parse_jslogo_random_squares_and_blocks() {
        let src = r#"
to square :length
  repeat 4 [ fd :length rt 90 ]
end
to randomcolor
  setcolor pick [ red orange yellow green blue violet ]
end
clearscreen
repeat 36 [ randomcolor square random 200 rt 10 ]
"#;
        let tokens = Lexer::new(src).tokenize().unwrap();
        let mut parser = Parser::new(tokens);
        let program = parser.parse_program().expect("random squares should parse");
        assert_eq!(program.procedures.len(), 2);

        if let ExprKind::Call { name, args } = &program.expressions[1].kind {
            assert_eq!(name, "repeat");
            if let ExprKind::List(items) = &args[1].kind {
                let block_tokens = Parser::flatten_list_items(items, args[1].span);
                let block_exprs = Parser::with_arities(block_tokens, parser.arities().clone())
                    .parse_expressions()
                    .expect("repeat body should parse");
                assert_eq!(block_exprs.len(), 3);
            } else {
                panic!("expected List for repeat block");
            }
        } else {
            panic!("expected Call for repeat");
        }
    }

    #[test]
    fn parse_errors() {
        for bad in [
            "repeat 4 [ fd 10",
            "to broken :x\nfd :x",
            "nonexistent_cmd 42",
        ] {
            assert!(
                matches!(parse(bad), Err(LogoError::Parse { .. })),
                "expected Parse error for: {bad}"
            );
        }
    }
}
