//! wb-verify: an independent implementation of Wealth Buddy's core finance
//! maths and of the monthly survival simulator. It exists only to cross-check
//! the Python engine (`wb_calc`): CI fails if the two disagree by more than
//! one rupee in any monthly balance, or on any verdict (blueprint M1-12).
//!
//! It was written from the rules in docs/ENGINE.md, not translated line by line.

pub mod finance;
pub mod portfolio;
pub mod sim;
