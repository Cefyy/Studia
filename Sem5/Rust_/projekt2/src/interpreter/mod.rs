pub mod builtins;
pub mod env;

use crate::ast::{BinaryOp, Expr, ExprKind, ListItem, ProcDef, Program, UnaryOp, Value};
use crate::errors::{LogoError, Span};
use crate::interpreter::env::Env;
use crate::lexer::{Lexer, Token, TokenKind};
use crate::parser::Parser;
use crate::parser::arities::default_arities;
use crate::svg_backend::scene::Scene;
use rand::rngs::StdRng;
use rand::{RngExt, SeedableRng};
use std::collections::HashMap;

#[derive(Debug, Clone)]
pub enum ExecSignal {
    Value(Option<Value>),
    Stop,
}

pub struct Interpreter {
    pub env: Env,
    pub scene: Scene,
    pub stdout: Vec<String>,
    pub print_to_console: bool,
    pub arities: HashMap<String, usize>,
    rng: StdRng,
}

impl Default for Interpreter {
    fn default() -> Self {
        Self::new()
    }
}

impl Interpreter {
    pub fn new() -> Self {
        Self {
            env: Env::new(),
            scene: Scene::new(),
            stdout: Vec::new(),
            print_to_console: false,
            arities: default_arities(),
            rng: StdRng::from_rng(&mut rand::rng()),
        }
    }

    pub fn with_console_output(mut self, enabled: bool) -> Self {
        self.print_to_console = enabled;
        self
    }

    pub fn with_seed(mut self, seed: u64) -> Self {
        self.rng = StdRng::seed_from_u64(seed);
        self
    }

    pub fn random_usize(&mut self, upper_exclusive: usize) -> usize {
        if upper_exclusive <= 1 {
            0
        } else {
            self.rng.random_range(0..upper_exclusive)
        }
    }

    pub fn emit_output(&mut self, text: String) {
        if self.print_to_console {
            println!("{text}");
        }
        self.stdout.push(text);
    }

    /// Rejestruje wszystkie procedury programu i wykonuje instrukcje główne.
    pub fn run_program(&mut self, program: &Program) -> Result<(), LogoError> {
        for proc_def in &program.procedures {
            self.arities
                .insert(proc_def.name.to_lowercase(), proc_def.params.len());
            self.env.define_proc(proc_def.clone());
        }

        match self.eval_exprs(&program.expressions)? {
            ExecSignal::Value(_) | ExecSignal::Stop => Ok(()),
        }
    }

    /// Pomocnicza metoda: leksowanie, parsowanie i uruchomienie kodu LOGO ze stringa.
    pub fn run_source(&mut self, source: &str) -> Result<(), LogoError> {
        let tokens = Lexer::new(source).tokenize()?;
        let mut parser = Parser::with_arities(tokens, self.arities.clone());
        let program = parser.parse_program()?;
        self.run_program(&program)
    }

    pub fn eval_exprs(&mut self, exprs: &[Expr]) -> Result<ExecSignal, LogoError> {
        let mut last_val = None;
        for expr in exprs {
            match self.eval_expr(expr)? {
                ExecSignal::Value(v) => last_val = v,
                ExecSignal::Stop => return Ok(ExecSignal::Stop),
            }
        }
        Ok(ExecSignal::Value(last_val))
    }

    pub fn eval_block(&mut self, items: &[ListItem], span: Span) -> Result<ExecSignal, LogoError> {
        let tokens = Parser::flatten_list_items(items, span);
        let mut parser = Parser::with_arities(tokens, self.arities.clone());
        let exprs = parser.parse_expressions()?;
        self.eval_exprs(&exprs)
    }

    pub fn eval_value(&mut self, expr: &Expr) -> Result<Value, LogoError> {
        match self.eval_expr(expr)? {
            ExecSignal::Value(Some(v)) => Ok(v),
            ExecSignal::Value(None) => Err(LogoError::Runtime {
                span: expr.span,
                message: "Expression did not output a value".to_string(),
            }),
            ExecSignal::Stop => Err(LogoError::Runtime {
                span: expr.span,
                message: "Unexpected STOP inside value expression".to_string(),
            }),
        }
    }

    pub fn eval_number(&mut self, expr: &Expr) -> Result<f64, LogoError> {
        let v = self.eval_value(expr)?;
        v.as_number().ok_or_else(|| LogoError::Runtime {
            span: expr.span,
            message: format!("Expected number, got {v}"),
        })
    }

    pub fn eval_bool(&mut self, expr: &Expr) -> Result<bool, LogoError> {
        let v = self.eval_value(expr)?;
        v.as_bool().ok_or_else(|| LogoError::Runtime {
            span: expr.span,
            message: format!("Expected boolean (true/false), got {v}"),
        })
    }

    pub fn eval_expr(&mut self, expr: &Expr) -> Result<ExecSignal, LogoError> {
        match &expr.kind {
            ExprKind::Number(n) => Ok(ExecSignal::Value(Some(Value::Number(*n)))),
            ExprKind::Word(s) => Ok(ExecSignal::Value(Some(Value::Word(s.clone())))),
            ExprKind::Variable(name) => {
                let val = self.env.get_var(name).cloned().ok_or_else(|| {
                    LogoError::Runtime {
                        span: expr.span,
                        message: format!("Variable ':{name}' has no value"),
                    }
                })?;
                Ok(ExecSignal::Value(Some(val)))
            }
            ExprKind::List(items) => Ok(ExecSignal::Value(Some(self.list_items_to_value(items)))),
            ExprKind::UnaryOp { op, operand } => {
                let n = self.eval_number(operand)?;
                let res = match op {
                    UnaryOp::Neg => -n,
                };
                Ok(ExecSignal::Value(Some(Value::Number(res))))
            }
            ExprKind::BinaryOp { op, left, right } => {
                let val = self.eval_binary(*op, left, right, expr.span)?;
                Ok(ExecSignal::Value(Some(val)))
            }
            ExprKind::Call { name, args } => self.eval_call(name, args, expr.span),
        }
    }

    fn eval_binary(
        &mut self,
        op: BinaryOp,
        left: &Expr,
        right: &Expr,
        span: Span,
    ) -> Result<Value, LogoError> {
        let l = self.eval_number(left)?;
        let r = self.eval_number(right)?;
        match op {
            BinaryOp::Sub => Ok(Value::Number(l - r)),
            BinaryOp::Mul => Ok(Value::Number(l * r)),
            BinaryOp::Div => {
                if r == 0.0 {
                    return Err(LogoError::DivisionByZero {
                        span,
                        message: "Division by zero".to_string(),
                    });
                }
                Ok(Value::Number(l / r))
            }
            BinaryOp::Lt => Ok(Value::Bool(l < r)),
        }
    }

    fn eval_call(
        &mut self,
        name: &str,
        args: &[Expr],
        span: Span,
    ) -> Result<ExecSignal, LogoError> {
        let lower = name.to_lowercase();

        if let Some(result) = builtins::dispatch_builtin(self, &lower, args, span)? {
            return Ok(result);
        }

        if let Some(proc_def) = self.env.get_proc(&lower).cloned() {
            let mut evaluated_args = Vec::with_capacity(args.len());
            for arg in args {
                evaluated_args.push(self.eval_value(arg)?);
            }
            let out = self.call_user_proc(proc_def, evaluated_args, span)?;
            return Ok(ExecSignal::Value(out));
        }

        Err(LogoError::Runtime {
            span,
            message: format!("Unknown procedure '{name}'"),
        })
    }

    pub fn call_user_proc(
        &mut self,
        proc_def: ProcDef,
        args: Vec<Value>,
        span: Span,
    ) -> Result<Option<Value>, LogoError> {
        let min_args = proc_def.params.len();
        let max_args = min_args + proc_def.optional_params.len();
        if args.len() < min_args || args.len() > max_args {
            return Err(LogoError::Runtime {
                span,
                message: format!(
                    "Procedure '{}' expects {}..={} argument(s), got {}",
                    proc_def.name,
                    min_args,
                    max_args,
                    args.len()
                ),
            });
        }

        let bindings: Vec<(String, Value)> = proc_def
            .params
            .iter()
            .cloned()
            .zip(args.iter().take(min_args).cloned())
            .collect();

        self.env.push_frame(bindings, span)?;

        for (i, opt) in proc_def.optional_params.iter().enumerate() {
            let val = if let Some(passed) = args.get(min_args + i) {
                passed.clone()
            } else {
                match self.eval_value(&opt.default_expr) {
                    Ok(v) => v,
                    Err(e) => {
                        self.env.pop_frame();
                        return Err(e);
                    }
                }
            };
            self.env.set_local_var(&opt.name, val);
        }

        let exec_res = self.eval_exprs(&proc_def.body);
        self.env.pop_frame();

        match exec_res? {
            ExecSignal::Value(v) => Ok(v),
            ExecSignal::Stop => Ok(None),
        }
    }

    /// Konwertuje listę elementów AST na wartość runtime `Value::List`.
    pub fn list_items_to_value(&self, items: &[ListItem]) -> Value {
        let mut out = Vec::new();
        let mut i = 0;

        while i < items.len() {
            match &items[i] {
                ListItem::Token(Token {
                    kind: TokenKind::Newline | TokenKind::Eof,
                    ..
                }) => {
                    i += 1;
                }
                ListItem::Token(Token {
                    kind: TokenKind::UnaryMinus | TokenKind::Minus,
                    ..
                }) => {
                    if let Some(ListItem::Token(Token {
                        kind: TokenKind::Number(n),
                        ..
                    })) = items.get(i + 1)
                    {
                        out.push(Value::Number(-n));
                        i += 2;
                    } else {
                        out.push(Value::Word("-".to_string()));
                        i += 1;
                    }
                }
                ListItem::Token(tok) => {
                    out.push(token_to_list_value(tok));
                    i += 1;
                }
                ListItem::List(sub, _) => {
                    out.push(self.list_items_to_value(sub));
                    i += 1;
                }
            }
        }

        Value::List(out)
    }
}

fn token_to_list_value(tok: &Token) -> Value {
    match &tok.kind {
        TokenKind::Number(n) => Value::Number(*n),
        TokenKind::QuotedWord(s) => Value::Word(format!("\"{s}")),
        TokenKind::Variable(v) => Value::Word(format!(":{v}")),
        TokenKind::Word(w) => Value::Word(w.clone()),
        TokenKind::Minus | TokenKind::UnaryMinus => Value::Word("-".to_string()),
        TokenKind::Mult => Value::Word("*".to_string()),
        TokenKind::Div => Value::Word("/".to_string()),
        TokenKind::Lt => Value::Word("<".to_string()),
        TokenKind::LParen => Value::Word("(".to_string()),
        TokenKind::RParen => Value::Word(")".to_string()),
        TokenKind::LBracket => Value::Word("[".to_string()),
        TokenKind::RBracket => Value::Word("]".to_string()),
        TokenKind::Newline | TokenKind::Eof => Value::Word(String::new()),
    }
}
