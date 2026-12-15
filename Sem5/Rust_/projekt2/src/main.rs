use anyhow::{Context, Result};
use clap::Parser as ClapParser;
use projekt2::interpreter::Interpreter;
use projekt2::lexer::Lexer;
use projekt2::parser::Parser;
use projekt2::svg_backend::{SvgOptions, save_scene_svg};
use std::fs;
use std::path::PathBuf;

#[derive(ClapParser, Debug)]
#[command(version, about = "LOGO language interpreter with SVG vector output")]
struct Cli {

    input: PathBuf,

    #[arg(short, long)]
    output: Option<PathBuf>,

    #[arg(long)]
    width: Option<f64>,

    #[arg(long)]
    height: Option<f64>,

    #[arg(long, default_value_t = 24.0)]
    margin: f64,

    #[arg(long)]
    dump_ast: bool,
}

fn main() -> Result<()> {
    let cli = Cli::parse();

    let source = fs::read_to_string(&cli.input)
        .with_context(|| format!("Failed to read input file '{}'", cli.input.display()))?;

    let tokens = Lexer::new(&source).tokenize()?;
    let program = Parser::new(tokens).parse_program()?;

    if cli.dump_ast {
        println!("{program:#?}");
        return Ok(());
    }

    let mut interpreter = Interpreter::new().with_console_output(true);
    interpreter.run_program(&program)?;

    let output_path = cli
        .output
        .unwrap_or_else(|| cli.input.with_extension("svg"));

    let options = SvgOptions {
        width: cli.width,
        height: cli.height,
        margin: cli.margin,
    };

    save_scene_svg(&interpreter.scene, &output_path, &options)
        .with_context(|| format!("Failed to write SVG file '{}'", output_path.display()))?;

    println!(
        "Rendered '{}' -> '{}' ({} vector element(s)).",
        cli.input.display(),
        output_path.display(),
        interpreter.scene.elements.len()
    );

    Ok(())
}
