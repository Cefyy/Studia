use std::collections::HashSet;

pub fn execute(code: &str) -> String {

    let parsed = code
        .chars()
        .filter(|c| !c.is_whitespace())
        .fold(Vec::new(), |mut acc: Vec<(char, String)>, c| {
            if c.is_ascii_alphabetic() {
                acc.push((c.to_ascii_uppercase(), String::new()));
            } else if c.is_ascii_digit() {
                if let Some(last) = acc.last_mut() {
                    last.1.push(c);
                }
            }
            acc
        });


    let commands = parsed.into_iter().flat_map(|(cmd, count_str)| {
        let count = count_str.parse::<usize>().unwrap_or(1);
        std::iter::repeat(cmd).take(count)
    });

    let mut visited = HashSet::new();
    visited.insert((0, 0));

    commands.fold((0, 0, 1, 0), |(x, y, dx, dy), cmd| {
        match cmd {
            'F' => {
                let nx = x + dx;
                let ny = y + dy;
                visited.insert((nx, ny));
                (nx, ny, dx, dy)
            }
            'L' => (x, y, dy, -dx),
            'R' => (x, y, -dy, dx),
            _ => (x, y, dx, dy), 
        }
    });


    let min_x = visited.iter().map(|p| p.0).min().unwrap_or(0);
    let max_x = visited.iter().map(|p| p.0).max().unwrap_or(0);
    let min_y = visited.iter().map(|p| p.1).min().unwrap_or(0);
    let max_y = visited.iter().map(|p| p.1).max().unwrap_or(0);

    (min_y..=max_y)
        .map(|y| {
            (min_x..=max_x)
                .map(|x| if visited.contains(&(x, y)) { '*' } else { ' ' })
                .collect::<String>()
        })
        .collect::<Vec<String>>()
        .join("\r\n")
}
#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_1()
    {

        assert_eq!(execute(""), "*");
    }
    #[test]
    fn test_2() {
        assert_eq!(execute("FFFFF"), "******");
    }

    #[test]
    fn test_3() {
        assert_eq!(execute("FFFFFLFFFFFLFFFFFLFFFFFL"), "******\r\n*    *\r\n*    *\r\n*    *\r\n*    *\r\n******");
    }
    #[test]
    fn test_4()
    {
        assert_eq!(execute("LFFFFFRFFFRFFFRFFFFFFF"), "    ****\r\n    *  *\r\n    *  *\r\n********\r\n    *   \r\n    *   ");
    }
    #[test]
    fn test_5()
    {
        assert_eq!(execute("LF5RF3RF3RF7"), "    ****\r\n    *  *\r\n    *  *\r\n********\r\n    *   \r\n    *   ");

    }
}