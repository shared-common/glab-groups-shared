package URI::Escape;

use strict;
use warnings;

use Encode qw(encode FB_CROAK);
use Exporter qw(import);

our @EXPORT_OK = qw(uri_escape_utf8);

sub uri_escape_utf8 {
    my ($value) = @_;
    $value = q{} unless defined $value;
    my $bytes = encode( "UTF-8", $value, FB_CROAK );
    $bytes =~ s/([^A-Za-z0-9\-._~])/sprintf( "%%%02X", ord($1) )/ge;
    return $bytes;
}

1;
