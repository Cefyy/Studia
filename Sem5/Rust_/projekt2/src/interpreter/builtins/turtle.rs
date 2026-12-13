use crate::ast::Value;
use crate::errors::{LogoError, Span};
use crate::interpreter::Interpreter;
use crate::interpreter::builtins::{expect_arity, expect_num};

pub fn handles(name: &str) -> bool {
    matches!(
        name,
        "fd"
            | "forward"
            | "bk"
            | "back"
            | "rt"
            | "right"
            | "lt"
            | "left"
            | "pu"
            | "penup"
            | "pd"
            | "pendown"
            | "hideturtle"
            | "showturtle"
            | "clearscreen"
            | "window"
            | "setcolor"
            | "setturtle"
    )
}

pub fn eval(
    interp: &mut Interpreter,
    name: &str,
    args: &[Value],
    span: Span,
) -> Result<Option<Value>, LogoError> {
    match name {
        "fd" | "forward" => {
            expect_arity(name, args, 1, span)?;
            interp.scene.forward(expect_num(name, &args[0], span)?);
            Ok(None)
        }
        "bk" | "back" => {
            expect_arity(name, args, 1, span)?;
            interp.scene.back(expect_num(name, &args[0], span)?);
            Ok(None)
        }
        "rt" | "right" => {
            expect_arity(name, args, 1, span)?;
            interp.scene.right(expect_num(name, &args[0], span)?);
            Ok(None)
        }
        "lt" | "left" => {
            expect_arity(name, args, 1, span)?;
            interp.scene.left(expect_num(name, &args[0], span)?);
            Ok(None)
        }
        "pu" | "penup" => {
            expect_arity(name, args, 0, span)?;
            interp.scene.turtle_mut().pen_down = false;
            Ok(None)
        }
        "pd" | "pendown" => {
            expect_arity(name, args, 0, span)?;
            interp.scene.turtle_mut().pen_down = true;
            Ok(None)
        }
        "hideturtle" => {
            expect_arity(name, args, 0, span)?;
            interp.scene.turtle_mut().turtle_visible = false;
            Ok(None)
        }
        "showturtle" => {
            expect_arity(name, args, 0, span)?;
            interp.scene.turtle_mut().turtle_visible = true;
            Ok(None)
        }
        "clearscreen" => {
            expect_arity(name, args, 0, span)?;
            interp.scene.clear_screen();
            Ok(None)
        }
        "window" => {
            expect_arity(name, args, 0, span)?;
            // Wektorowe płótno SVG jest domyślnie nieograniczone.
            Ok(None)
        }
        "setcolor" => {
            expect_arity(name, args, 1, span)?;
            interp.scene.turtle_mut().pen_color = args[0].as_word_string();
            Ok(None)
        }
        "setturtle" => {
            expect_arity(name, args, 1, span)?;
            let id_f = expect_num(name, &args[0], span)?;
            if id_f < 0.0 || !id_f.is_finite() {
                return Err(LogoError::Runtime {
                    span,
                    message: format!("'setturtle' expects a non-negative turtle id, got {id_f}"),
                });
            }
            interp.scene.set_turtle(id_f.round() as usize);
            Ok(None)
        }
        _ => unreachable!(),
    }
}
