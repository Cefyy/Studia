use projekt2::ast::{Expr, ExprKind, ListItem};
use projekt2::errors::Span;
use projekt2::lexer::Lexer;
use projekt2::parser::Parser;
use std::collections::HashMap;
use std::fs;
use std::path::Path;

fn verify_nested_code_blocks(exprs: &[Expr], arities: &HashMap<String, usize>, context: &str) {
    for expr in exprs {
        verify_expr_blocks(expr, arities, context);
    }
}

fn verify_expr_blocks(expr: &Expr, arities: &HashMap<String, usize>, context: &str) {
    match &expr.kind {
        ExprKind::UnaryOp { operand, .. } => verify_expr_blocks(operand, arities, context),
        ExprKind::BinaryOp { left, right, .. } => {
            verify_expr_blocks(left, arities, context);
            verify_expr_blocks(right, arities, context);
        }
        ExprKind::Call { name, args } => {
            for arg in args {
                verify_expr_blocks(arg, arities, context);
            }

            let code_arg_indices: &[usize] = match name.as_str() {
                "repeat" | "if" | "foreach" => &[1],
                _ => &[],
            };

            for &idx in code_arg_indices {
                if let Some(arg) = args.get(idx)
                    && let ExprKind::List(items) = &arg.kind
                {
                    verify_block(items, arg.span, arities, context, name);
                }
            }
        }
        _ => {}
    }
}

fn verify_block(
    items: &[ListItem],
    span: Span,
    arities: &HashMap<String, usize>,
    context: &str,
    owner: &str,
) {
    let tokens = Parser::flatten_list_items(items, span);
    let mut sub_parser = Parser::with_arities(tokens, arities.clone());
    let parsed = sub_parser.parse_expressions().unwrap_or_else(|e| {
        panic!("Failed to parse code block inside `{owner}` in {context}: {e}")
    });
    verify_nested_code_blocks(&parsed, arities, context);
}

#[test]
fn parse_all_example_logo_files() {
    let examples_dir = Path::new(env!("CARGO_MANIFEST_DIR")).join("examples");
    let mut files: Vec<_> = fs::read_dir(&examples_dir)
        .expect("examples/ directory should exist")
        .filter_map(|entry| entry.ok().map(|e| e.path()))
        .filter(|path| path.extension().and_then(|s| s.to_str()) == Some("logo"))
        .collect();
    files.sort();

    assert_eq!(files.len(), 7, "Expected exactly 7 .logo files in examples/");

    for path in &files {
        let name = path.display().to_string();
        let src = fs::read_to_string(path)
            .unwrap_or_else(|e| panic!("Failed to read {name}: {e}"));
        let tokens = Lexer::new(&src)
            .tokenize()
            .unwrap_or_else(|e| panic!("Lexing failed for {name}: {e}"));
        let mut parser = Parser::new(tokens);
        let program = parser
            .parse_program()
            .unwrap_or_else(|e| panic!("Parsing failed for {name}: {e}"));

        let arities = parser.arities().clone();
        for proc_def in &program.procedures {
            verify_nested_code_blocks(&proc_def.body, &arities, &name);
        }
        verify_nested_code_blocks(&program.expressions, &arities, &name);
    }
}

#[test]
fn parse_procedure_called_before_definition() {
    let src = r#"
        draw_star 80 5
        to draw_star :len :points
          repeat :points [ fd :len rt 180 - 180 / :points ]
        end
    "#;
    let tokens = Lexer::new(src).tokenize().unwrap();
    let mut parser = Parser::new(tokens);
    let program = parser.parse_program().unwrap();

    assert_eq!(program.procedures.len(), 1);
    assert_eq!(program.expressions.len(), 1);
    verify_nested_code_blocks(&program.procedures[0].body, parser.arities(), "inline");
}
