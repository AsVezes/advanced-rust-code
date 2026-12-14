~~~rust
use sensor_ingest::label;

#[label("frame inspection")]
fn first<T>(slice: &[T]) -> Option<&T> {
    slice.first()
}

fn main() {
    assert_eq!(first(&[10, 20]), Some(&10));
    assert_eq!(first_label(), "frame inspection");
}
~~~

~~~rust,compile_fail,expected string literal
use sensor_ingest::label;

#[label(17)]
fn run() {}

fn main() {}
~~~

~~~rust,compile_fail,E0428
use sensor_ingest::label;

#[label("batch")]
fn run() {}

fn run_label() -> &'static str { "manual" }

fn main() {}
~~~

~~~rust
use std::time::{Duration, Instant};

pub fn total(input: &[u8]) -> usize {
    input.iter().map(|&n| usize::from(n)).sum()
}

pub fn timed_total(input: &[u8]) -> (usize, Duration) {
    let started = Instant::now();
    let result = total(input);
    (result, started.elapsed())
}

fn main() {
    let input = [2, 5, 6];
    let (result, _) = timed_total(&input);
    assert_eq!(result, total(&input));
}
~~~

~~~text
#[proc_macro_attribute]
pub fn timed(args: TokenStream, input: TokenStream) -> TokenStream {
    if !args.is_empty() {
        return Error::new(
            proc_macro2::Span::call_site(),
            "timed takes no attribute arguments",
        )
        .into_compile_error()
        .into();
    }
    let function = parse_macro_input!(input as ItemFn);
    let sig = &function.sig;
    if !sig.inputs.is_empty()
        || !sig.generics.params.is_empty()
        || sig.generics.where_clause.is_some()
        || sig.asyncness.is_some()
        || sig.constness.is_some()
        || sig.unsafety.is_some()
        || sig.abi.is_some()
        || sig.variadic.is_some()
    {
        return Error::new_spanned(sig, "expected a safe, synchronous, non-generic Rust function with no arguments")
            .into_compile_error()
            .into();
    }

    let name = &sig.ident;
    let wrapper = format_ident!("timed_{name}", span = name.span());
    let visibility = &function.vis;
    let result = match &sig.output {
        syn::ReturnType::Default => quote!(()),
        syn::ReturnType::Type(_, ty) => quote!(#ty),
    };
    quote! {
        #function
        #visibility fn #wrapper() -> (#result, ::std::time::Duration) {
            let started = ::std::time::Instant::now();
            let result = #name();
            (result, started.elapsed())
        }
    }
    .into()
}
~~~

~~~text
use sensor_ingest_macros::timed;

#[timed]
pub fn total() -> usize {
    [2_u8, 5, 6].into_iter().map(usize::from).sum()
}

#[test]
fn preserves_result() {
    assert_eq!(timed_total().0, total());
}
~~~
